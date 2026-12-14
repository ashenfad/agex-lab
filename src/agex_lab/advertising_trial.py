"""Round 15. Run authors first, then consumers of their archived projects."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import authoring_trial, ergonomics
from .advertising import CASES, MODELS, fixture, jobs, setup
from .benchmark import archive, unpack
from .commons import protocol
from .connected import solve
from .ergonomics import Meter
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS as PROVIDERS
from .runner import Live, save

TARGET = 2.0
CONFIG = {"max_steps": 16, "max_tokens": 6000}
STAGES = ("author", "consumer")


def manifest():
    base = authoring_trial.manifest()
    return {
        "study": "advertising",
        "jobs": {s: jobs(s) for s in STAGES},
        "models": {m: PROVIDERS[m] for m in MODELS},
        "target": TARGET,
        "settings": CONFIG,
        "sdk": base["sdk"],
        "versions": base["versions"],
        "code": base["code"] | protocol(["advertising", "advertising_trial"]),
        "author": base["fixtures"],
        "consumer": {
            c: [
                {"input": digest(b), "expected": a}
                for b, a in (fixture(c, i) for i in range(3))
            ]
            for c in CASES
        },
    }


def prepare(base, job):
    _, case, arm, *parent = job
    source = None
    if parent and arm != "baseline":
        folder = base / "author" / parent[0] / case / arm
        data = (folder / "tree.tar").read_bytes()
        if digest(data) != load(folder / "result.json")["tree"]:
            raise ValueError("Author tree changed")
        source = unpack(data)
    kw = setup(job, source)
    spec = {
        "primer": kw["primer"],
        "prompt": kw["prompt"],
        "inputs": digest(archive(kw["tree"])),
        "history": {
            sid: digest(archive(files)) for sid, (files, _) in kw["history"].items()
        },
    }
    return kw, spec


def execute(job, *, base, stage):
    folder = base.joinpath(stage, *job)
    if (folder / "result.json").exists():
        return
    kw, spec = prepare(base, job)
    freeze(folder / "request.json", spec)
    key = "/".join((stage, *job))
    meter = Meter(base, job[0], key)
    provider = Live(meter)
    client = provider.model.provider.client
    timeout = copy(client.timeout)
    timeout.connect = 30
    client.timeout = timeout
    with patch.object(ergonomics, "TARGET", TARGET):
        result, trace, tree = solve(provider, config=CONFIG, **kw)
    # The read-only import projection is not part of a saved workspace.
    data = archive({k: b for k, b in tree.items() if not k.startswith("libs/")})
    (folder / "tree.tar").write_bytes(data)
    save(folder / "trace.json", trace)
    result.update(
        tree=digest(data),
        trace=digest((folder / "trace.json").read_bytes()),
        requests=len(meter.calls),
        usd=sum(c["usd"] for c in meter.calls),
    )
    save(folder / "result.json", result)
    print(
        key, result["status"], result["requests"], round(result["usd"], 5), flush=True
    )


def verify(base, stage):
    ledger = load(base / "ledger.json")
    keys = set()
    for job in jobs(stage):
        key = "/".join((stage, *job))
        keys.add(key)
        folder = base / key
        _, spec = prepare(base, job)
        freeze(folder / "request.json", spec)
        result = load(folder / "result.json")
        calls = [r for r in ledger if r["label"] == key]
        if (
            result["provider_error"]
            or result["status"] == "interrupted"
            or not calls
            or any(c["reserved"] for c in calls)
            or result["requests"] != len(calls)
            or result["usd"] != sum(c["usd"] for c in calls)
            or digest((folder / "tree.tar").read_bytes()) != result["tree"]
            or digest((folder / "trace.json").read_bytes()) != result["trace"]
        ):
            raise ValueError(f"Invalid artifacts or cost for {key}")
    if any(
        c["label"].startswith(stage + "/") and c["label"] not in keys for c in ledger
    ):
        raise ValueError("Unmatched ledger rows")
    freeze(
        base / (stage + ".json"),
        {k: digest((base / k / "result.json").read_bytes()) for k in sorted(keys)},
    )


def run(base, stage, workers, live):
    authoring_trial.preflight()
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest())
        if stage == "consumer":
            verify(base, "author")
        for job in jobs(stage):
            folder = base.joinpath(stage, *job)
            folder.mkdir(parents=True, exist_ok=True)
            _, spec = prepare(base, job)
            freeze(folder / "request.json", spec)
        print("Preflight passed", stage, len(jobs(stage)), flush=True)
        if live:
            if (base / "ledger.json").exists():
                for c in load(base / "ledger.json"):
                    if (
                        c["reserved"]
                        or not (base / c["label"] / "result.json").exists()
                    ):
                        raise ValueError("Inspect incomplete calls before resuming")
            with ProcessPoolExecutor(
                max_workers=workers, mp_context=get_context("spawn")
            ) as pool:
                list(pool.map(partial(execute, base=base, stage=stage), jobs(stage)))
        if any(
            base.joinpath(stage, *job, "result.json").exists() for job in jobs(stage)
        ):
            verify(base, stage)
        freeze(base / "manifest.json", manifest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.output.resolve(), args.stage, args.workers, args.live)
