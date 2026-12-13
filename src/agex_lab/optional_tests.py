"""Matched Luna and Haiku follow-up with optional testing advice."""

import argparse
import fcntl
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import primer_trial, runtime_report, runtime_trial
from .commons import protocol
from .interfaces import freeze
from .pilot import load

HINT = (
    "Run the requested program and verify its output first. If you add tests, "
    "import the app directly and use ws-pytest with plain assertions. "
    "The workspace is already importable. Skip sys.path edits, import pytest and fixtures."
)
MODELS = ("luna", "haiku")


def plan(baseline):
    original = primer_trial.manifest()
    expected = original | {
        "study": "runtime",
        "teaching": runtime_trial.TEACHING,
        "code": original["code"] | protocol(["runtime_trial"]),
    }
    if load(baseline / "manifest.json") != json.loads(json.dumps(expected)):
        raise ValueError("Expected Round 11 runtime with identical SDKs and tasks")
    jobs = [j for j in original["jobs"] if j[0] in MODELS]
    for job in jobs:
        if (
            load(baseline.joinpath(*job, "request.json"))
            != runtime_trial.prepare(job)[1]
        ):
            raise ValueError(f"Unmatched baseline request at {job}")
    return expected | {
        "study": "optional-tests",
        "teaching": HINT,
        "jobs": jobs,
        "models": {m: original["models"][m] for m in MODELS},
        "code": expected["code"] | protocol(["optional_tests"]),
    }


def execute(job, *, base):
    with patch.object(runtime_trial, "TEACHING", HINT):
        runtime_trial.execute(job, base=base)


def run(baseline, base, workers):
    study = plan(baseline)
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        freeze(base / "manifest.json", study)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            list(pool.map(partial(execute, base=base), study["jobs"]))
        freeze(base / "manifest.json", plan(baseline))


def report(baseline, base):
    study = plan(baseline)
    with patch.object(runtime_trial, "TEACHING", HINT):
        rows = runtime_report.audit(base, study, taught=True)
    runtime_report.write(base, "results.jsonl", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.live:
        run(args.baseline, args.output, args.workers)
    report(args.baseline, args.output)
