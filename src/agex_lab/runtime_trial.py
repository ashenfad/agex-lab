"""Round 11. Replay the complete primer study with teaching, then runtime changes."""

import argparse
import fcntl
import json
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import connected, primer_trial
from .commons import protocol
from .interfaces import freeze
from .pilot import load

TEACHING = (
    "Run the requested program and verify its output before writing additional tests. "
    "Use ws-pytest with plain assert statements in tests/test_*.py for unit tests. "
    "Test functions directly rather than launching subprocesses."
)
original_workspace = connected.workspace
original_prepare = primer_trial.prepare


@contextmanager
def testing_workspace(history, tree):
    from nontainer.wspytest import register_wspytest

    with original_workspace(history, tree) as (ws, view, listings):
        register_wspytest(ws)
        if "ws-pytest" not in ws.runtime.commands:
            raise RuntimeError("This executor lacks ws-pytest")
        yield ws, view, listings


def prepare(job):
    kw, request = original_prepare(job)
    primer = kw["primer"] + "\n" + TEACHING
    return kw | {"primer": primer}, request | {"primer": primer}


def check_plan(original, teaching=None):
    base = load(original / "manifest.json")
    current = primer_trial.manifest()
    if json.loads(json.dumps(current | {"sdk": base["sdk"]})) != base:
        raise ValueError("Round 10 tasks, settings or model list changed")
    if not teaching and current["sdk"] != base["sdk"]:
        raise ValueError("Teaching must use the original SDKs")
    phase = "runtime" if teaching else "teaching"
    plan = current | {
        "study": phase,
        "teaching": TEACHING,
        "code": current["code"] | protocol(["runtime_trial"]),
    }
    if teaching:
        expected = plan | {"study": "teaching", "sdk": base["sdk"]}
        if load(teaching / "manifest.json") != json.loads(json.dumps(expected)):
            raise ValueError("Invalid teaching baseline")
        if current["sdk"] == base["sdk"]:
            raise ValueError("Expected updated SDKs for the runtime phase")
    for job in primer_trial.jobs():
        key = Path(*job) / "request.json"
        if load(original / key) != original_prepare(job)[1]:
            raise ValueError(f"Original request changed at {job}")
        if teaching and load(teaching / key) != prepare(job)[1]:
            raise ValueError(f"Teaching request changed at {job}")
    return plan


def execute(job, *, base):
    # Reuse Round 10's frozen provider, pricing and artifact code, with
    # process-local substitutions only for the two interventions.
    with (
        patch.object(connected, "workspace", testing_workspace),
        patch.object(primer_trial, "prepare", prepare),
    ):
        primer_trial.execute(job, base=base)


def run(original, base, teaching, workers):
    plan = check_plan(original, teaching)
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", plan)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            list(pool.map(partial(execute, base=base), primer_trial.jobs()))
        freeze(base / "manifest.json", check_plan(original, teaching))
        ledger = load(base / "ledger.json")
        print(
            len(ledger),
            "calls",
            sum(c["usd"] for c in ledger),
            "USD",
            sum(c["reserved"] for c in ledger),
            "outstanding",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--teaching", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    run(args.original, args.output, args.teaching, args.workers)
