"""Round 20 calendar discovery. Offline controls unless --live is supplied."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.providers.scripted import ScriptedProvider
from nontainer.adapters.tools import Toolset
from nontainer.conformance.corpus import says

from . import ergonomics
from .benchmark import archive
from .calendar_service import HINT, jobs, prompt, world
from .commons import protocol
from .communication import PRIMER
from .communication_trial import LIMITS
from .communication_trial import manifest as previous
from .ergonomics import EXTRA, Meter
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Agent, Live, Settings, dump_run, export_tree, save

TARGET = 3.5


def manifest():
    plan = previous()
    plan["code"].update(
        protocol(["calendar_service", "calendar_grade", "calendar_trial"])
    )
    return plan | {"study": "calendar", "target": TARGET, "jobs": jobs()}


def conduct(job, provider):
    case, _, hint, _ = job
    with world(job) as (ws, view, head, calls):
        primer = PRIMER + "\n" + view.primer + ("\n" + HINT if hint == "hint" else "")
        tools = Toolset(ws)
        agent = Agent(
            provider,
            primer=primer,
            max_steps=LIMITS["max_steps"],
            settings=Settings(max_tokens=LIMITS["max_tokens"], extra={"timeout": 90}),
        )
        with closing(agent.session(ws, toolset=tools)) as s:
            req = {
                "head": head,
                "system": s._system().text,
                "tools": {t.name: t.description for t in tools.tools()},
                "prompt": prompt(case),
            }
            before = export_tree(ws, view.mounts)
            out = s.say(req["prompt"])
            if getattr(provider, "failure", None) or out.status == "interrupted":
                raise RuntimeError(
                    f"{job} interrupted: {getattr(provider, 'failure', None)}"
                )
            trace = dump_run(s.runs[-1])
            tree = export_tree(ws, view.mounts)
            req["calls"] = calls
            return req, before, trace, tree, out.status


def execute(job, *, base):
    label = "/".join(job)
    folder = base / label
    folder.mkdir(parents=True, exist_ok=True)
    meter = Meter(base, job[1], label)
    with patch.dict(MODELS, EXTRA):
        provider = Live(meter)
    client = provider.model.provider.client
    timeout = copy(client.timeout)
    timeout.connect = 30
    client.timeout = timeout
    with patch.object(ergonomics, "TARGET", TARGET):
        req, before, trace, tree, status = conduct(job, provider)
    save(folder / "request.json", req)
    save(folder / "trace.json", trace)
    (folder / "before.tar").write_bytes(archive(before))
    (folder / "tree.tar").write_bytes(archive(tree))
    hashes = {
        p.name: digest(p.read_bytes())
        for p in folder.iterdir()
        if p.name in ("request.json", "trace.json", "tree.tar", "before.tar")
    }
    result = {
        "status": status,
        "requests": len(meter.calls),
        "usd": sum(r["usd"] for r in meter.calls),
        "hashes": hashes,
    }
    save(folder / "result.json", result)
    print(label, status, result["requests"], round(result["usd"], 5), flush=True)


def run(base, live, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest())
        for job in jobs():
            if job[1] == "luna":
                req, _, trace, _, _ = conduct(job, ScriptedProvider([says("ok")]))
                assert trace["messages"][0]["parts"][0]["text"] == req["prompt"]
        print("Offline controls passed", flush=True)
        if not live:
            return
        ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
        if any(
            r["reserved"] or not (base / r["label"] / "result.json").exists()
            for r in ledger
        ):
            raise ValueError("Inspect interrupted trial before resuming")
        todo = [j for j in jobs() if not base.joinpath(*j, "result.json").exists()]
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            list(pool.map(partial(execute, base=base), todo))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.base, args.live, args.workers)
