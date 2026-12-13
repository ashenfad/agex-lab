"""Separate Round 14 positive control. Only --live makes metered calls."""

import argparse
from pathlib import Path
from unittest.mock import patch

from . import authoring_trial as trial
from .commons import protocol

DEMAND = (
    " A second project needs to call solve(case) without your app or its files."
    " Offer it as a reusable package in the commons and use that package in app.py."
)
CELLS = [
    (m, c, "demand") for m, c, arm in trial.jobs() if c != "one-off" and arm == "info"
]
original_request = trial.request
original_manifest = trial.manifest
original_execute = trial.execute


def request(case, arm):
    assert arm == "demand"
    spec = original_request(case, "info")
    spec["prompts"][0] += DEMAND
    return spec


def manifest():
    spec = original_manifest()
    spec["study"] = "authoring-demand"
    spec["code"].update(protocol(["authoring_demand"]))
    return spec


def execute(job, *, base):
    # Spawned workers import a fresh trial module.
    with patch.object(trial, "request", request), patch.object(trial, "TARGET", 0.5):
        original_execute(job, base=base)


def run(output, workers, live):
    # Preserve the original study and its code fingerprints for offline audits.
    with (
        patch.object(trial, "jobs", return_value=CELLS),
        patch.object(trial, "request", request),
        patch.object(trial, "manifest", manifest),
        patch.object(trial, "execute", execute),
        patch.object(trial, "TARGET", 0.5),
    ):
        trial.run(output, workers, live)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.output.resolve(), args.workers, args.live)
