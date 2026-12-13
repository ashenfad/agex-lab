"""Run Round 18 locally, with provider requests only under --live."""

import argparse
import fcntl
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import closing
from copy import copy
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from . import ergonomics
from .benchmark import archive
from .commons import protocol
from .communication import delivered, files
from .communication_trial import LIMITS
from .communication_trial import manifest as previous
from .ergonomics import EXTRA, Meter
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Agent, Live, Settings, dump_run, save
from .standing import ARMS, OWNER, check_opening, jobs, sources, world
from .standing_grade import preflight

TARGET = 4.8


def manifest(trees):
    plan = previous()
    plan["code"].update(protocol(["standing", "standing_trial", "standing_grade"]))
    return plan | {
        "study": "standing",
        "jobs": jobs(),
        "target": TARGET,
        "parents": {
            "/".join(pair): digest(archive(source)) for pair, source in trees.items()
        },
    }


def conduct(job, source, provider, folder=None):
    with world(job, source) as (store, ws, view, tools, spec):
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
            check_opening(trace, source, job[0])
            if ws.inbox().pending() or ws.inbox().delivered():
                raise ValueError("Unconsumed note")
            if folder:
                save(folder / "trace.json", trace)
                (folder / "tree.tar").write_bytes(archive(files(ws, view)))
                return {
                    "status": out.status,
                    "elapsed": round(elapsed, 2),
                    "head": spec["head"],
                    "notes": delivered(store, [OWNER]),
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


def execute(job, source, *, base):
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
        result = conduct(job, source, provider, folder)
    result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
    save(folder / "result.json", result)
    print(
        label, result["status"], result["requests"], round(result["usd"], 5), flush=True
    )


def run(parent, base, live, workers):
    trees = sources(parent)
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest(trees))
        preflight(trees)
        for (kind, author), source in trees.items():
            for arm in ARMS:
                conduct(
                    (kind, "luna", author, "affected", arm),
                    source,
                    ScriptedProvider([says("ok")]),
                )
        print("Offline controls passed", flush=True)
        if not live:
            return

        def ledger():
            return load(base / "ledger.json") if (base / "ledger.json").exists() else []

        if any(
            r["reserved"] or not (base / r["label"] / "result.json").exists()
            for r in ledger()
        ):
            raise ValueError("Inspect interrupted trial before resuming")
        todo = [j for j in jobs() if not base.joinpath(*j, "result.json").exists()]
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            active = set()
            while todo or active:
                remaining = TARGET - sum(
                    r["usd"] for r in ledger() if not r["reserved"]
                )
                slots = min(workers, max(1, int(remaining / 0.28)))
                while todo and len(active) < slots:
                    if remaining <= 0:
                        raise RuntimeError("Spending target reached")
                    job = todo.pop(0)
                    active.add(
                        pool.submit(execute, job, trees[job[0], job[2]], base=base)
                    )
                done, active = wait(active, return_when=FIRST_COMPLETED)
                for future in done:
                    future.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.parent, args.base, args.live, args.workers)
