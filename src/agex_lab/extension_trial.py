"""Run Round 19 locally, with provider requests only under --live."""

import argparse
import fcntl
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from copy import copy
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from . import ergonomics
from .benchmark import archive
from .commons import protocol
from .communication_trial import manifest as previous
from .ergonomics import EXTRA, Meter
from .extension import AUTHORS, conduct, jobs
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Live, save
from .standing import sources

TARGET = 4.8


def manifest(trees):
    plan = previous()
    plan["code"].update(
        protocol(
            [
                "standing",
                "standing_grade",
                "standing_report",
                "extension",
                "extension_trial",
                "extension_grade",
            ]
        )
    )
    return plan | {
        "study": "extensions",
        "jobs": jobs(),
        "target": TARGET,
        "parents": {pair: digest(archive(source)) for pair, source in trees.items()},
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
        records = conduct(job, source, provider)
    hashes = {}
    for i, record in enumerate(records):
        for name in ("tree", "before"):
            (folder / f"{i}-{name}.tar").write_bytes(archive(record.pop(name)))
        for name in ("request", "trace"):
            save(folder / f"{i}-{name}.json", record.pop(name))
        for path in folder.glob(f"{i}-*"):
            hashes[path.name] = digest(path.read_bytes())
    result = {
        "records": records,
        "hashes": hashes,
        "status": "/".join(r["status"] for r in records),
    }
    result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
    save(folder / "result.json", result)
    print(
        label, result["status"], result["requests"], round(result["usd"], 5), flush=True
    )


def run(parent, base, live, workers):
    trees = {kind: sources(parent)[kind, author] for kind, author in AUTHORS.items()}
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest(trees))
        for j in jobs():
            if j[1] == "luna":
                records = conduct(
                    j, trees.get(j[2]), ScriptedProvider([says("ok"), says("ok")])
                )
                if j[0] == "B" and not records[1]["notice"]:
                    raise ValueError("Missing notice in control")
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
                    active.add(pool.submit(execute, job, trees.get(job[2]), base=base))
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
