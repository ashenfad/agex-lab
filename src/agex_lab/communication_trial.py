"""Run matched maintenance and communication trials. Offline unless --live."""

import argparse
import fcntl
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import closing
from copy import copy
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

import agex
from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from . import ergonomics
from .benchmark import archive
from .commons import protocol
from .communication import ARMS, CHANGES, OWNER, delivered, files, jobs, world
from .communication_grade import preflight
from .ergonomics import EXTRA, SPECS, Meter, sdk
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Agent, Live, Settings, dump_run, save

TARGET = 4.8
LIMITS = {"max_steps": 12, "max_tokens": 2500}


def manifest():
    root = Path(agex.__file__).parent
    return {
        "study": "communication",
        "target": TARGET,
        "models": SPECS,
        "jobs": jobs(),
        "limits": LIMITS,
        "sdk": sdk()
        | {
            "agex": digest(
                "".join(
                    f"{p.relative_to(root)} {digest(p.read_bytes())}\n"
                    for p in sorted(root.rglob("*.py"))
                ).encode()
            )
        },
        "versions": {
            p: version(p)
            for p in (
                "agex",
                "termish",
                "nontainer",
                "sandtrap",
                "monkeyfs",
                "genai-prices",
                "pydantic-ai-slim",
            )
        },
        "code": protocol(
            [
                "communication",
                "communication_trial",
                "communication_grade",
                "ergonomics",
                "runner",
                "benchmark",
                "interfaces",
                "discovery",
                "evolution_report",
            ]
        ),
    }


def check_opening(job, trace, prompt):
    stage, _, case, arm = job
    messages = trace["messages"]
    count = int(arm in ("passive", "direct", "both"))
    if (
        messages[count]["parts"][0]["text"] != prompt
        or messages[count]["role"] != "user"
    ):
        raise ValueError("Prompt drift or unexpected opening")
    if stage == "A":
        text = messages[0]["parts"][0]["text"] if count else ""
        if (
            text.count("event from ws-lib " + OWNER) != int(arm in ("passive", "both"))
            or text.count("event from session " + OWNER)
            != int(arm in ("direct", "both"))
            or text.count(CHANGES[case]) != int(count) + int(arm == "both")
        ):
            raise ValueError("Mismatched opening notes")


def conduct(job, provider, folder=None):
    with world(job) as (store, ws, view, tools, spec):
        before = archive(files(ws, view))
        agent = Agent(
            provider,
            primer=spec["primer"],
            max_steps=LIMITS["max_steps"],
            settings=Settings(max_tokens=LIMITS["max_tokens"], extra={"timeout": 90}),
        )
        with closing(agent.session(ws, toolset=tools)) as session:
            if (
                len(session.runs) != 1
                or [m.text for m in session.runs[0].messages] != spec["history"]
            ):
                raise ValueError("Wrong prior turn")
            if folder:
                (folder / "before.tar").write_bytes(before)
                save(
                    folder / "request.json",
                    spec
                    | {
                        "system": session._system().text,
                        "tools": {t.name: t.description for t in tools.tools()},
                    },
                )
            start = time.monotonic()
            out = session.say(spec["prompt"])
            elapsed = time.monotonic() - start
            if getattr(provider, "failure", None) or out.status == "interrupted":
                raise RuntimeError(
                    f"{job} stopped: {getattr(provider, 'failure', None)} {out.message}"
                )
            trace = dump_run(session.runs[-1])
            check_opening(job, trace, spec["prompt"])
            if ws.inbox().pending() or ws.inbox().delivered():
                raise ValueError("Unconsumed note")
            if folder:
                save(folder / "trace.json", trace)
                (folder / "tree.tar").write_bytes(archive(files(ws, view)))
                return {
                    "status": out.status,
                    "elapsed": round(elapsed, 2),
                    "head": spec["head"],
                    "notes": delivered(store, spec["peers"]),
                    "hashes": {
                        p: digest((folder / p).read_bytes())
                        for p in (
                            "request.json",
                            "before.tar",
                            "tree.tar",
                            "trace.json",
                        )
                    },
                }


def execute(job, *, base):
    label = "/".join(job)
    folder = base / label
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "result.json").exists():
        return
    meter = Meter(base, job[1], label)
    with patch.dict(MODELS, EXTRA):
        provider = Live(meter)
    client = provider.model.provider.client
    timeout = copy(client.timeout)
    timeout.connect = 30
    client.timeout = timeout
    with patch.object(ergonomics, "TARGET", TARGET):
        result = conduct(job, provider, folder)
    result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
    save(folder / "result.json", result)
    print(
        label, result["status"], result["requests"], round(result["usd"], 5), flush=True
    )


def run(base, live, limit, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest())
        preflight()
        for arm in ARMS:
            for case in CHANGES:
                conduct(("A", "luna", case, arm), ScriptedProvider([says("ok")]))
        print("Offline controls passed", flush=True)
        if live:
            ledger = (
                load(base / "ledger.json") if (base / "ledger.json").exists() else []
            )
            if any(
                c["reserved"] or not (base / c["label"] / "result.json").exists()
                for c in ledger
            ):
                raise ValueError("Check interrupted requests before resuming")
            with ProcessPoolExecutor(
                max_workers=workers, mp_context=get_context("spawn")
            ) as pool:
                todo = [
                    job
                    for job in jobs()[:limit]
                    if not (base.joinpath(*job) / "result.json").exists()
                ]
                active = set()
                while todo or active:
                    ledger = (
                        load(base / "ledger.json")
                        if (base / "ledger.json").exists()
                        else []
                    )
                    remaining = TARGET - sum(
                        r["usd"] for r in ledger if not r["reserved"]
                    )
                    # Reduce concurrency near the shared soft target. Account
                    # for the per-request reservations of other workers.
                    slots = min(workers, max(1, int(remaining / 0.28)))
                    while todo and len(active) < slots:
                        if remaining <= 0:
                            raise RuntimeError("Budget exhausted")
                        active.add(pool.submit(execute, todo.pop(0), base=base))
                    done, active = wait(active, return_when=FIRST_COMPLETED)
                    for future in done:
                        future.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--limit", type=int, default=len(jobs()))
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.base, args.live, args.limit, args.workers)
