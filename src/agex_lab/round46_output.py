"""Separate diagnostic for DeepSeek's output cap, sharing the first study's ledger."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import round27, round30_models, round46
from .commons import protocol
from .interfaces import freeze
from .pilot import load
from .round45 import SPECS, manifest

MAX_OUTPUT = 16384


def trial(base, source, builder, phase):
    # Keep the identical cell protocol. Expand both the provider setting
    # and maximum-charge reservation. All calls still lock the same ledger.
    def shared_meter(root, model, label):
        return round30_models.Meter(base, model, "extended/" + label)

    with (
        patch.object(round27, "MAX_OUTPUT", MAX_OUTPUT),
        patch.object(round30_models, "MAX_OUTPUT", MAX_OUTPUT),
        patch.object(round46, "Meter", shared_meter),
    ):
        round46.cell(base / "extended", source, builder, "deepseek", phase)


def run(base, source, phase):
    plan = manifest(True)
    plan["code"].update(protocol(["round46", "communication"]))
    declared = load(base / "manifest.json")
    if any(declared[k] != v for k, v in plan.items()):
        raise ValueError("Runtime changed")
    root = base / "extended"
    root.mkdir(exist_ok=True)
    with (root / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            root / "manifest.json",
            {
                "experiment": declared,
                "output": MAX_OUTPUT,
                "code": protocol(["round46_output"]),
            },
        )
        for b in SPECS:
            if (
                load(source / b / "07/result.json")["snapshot"]
                != declared["sources"][b]
            ):
                raise ValueError("Different source")
        with ProcessPoolExecutor(
            max_workers=2, mp_context=get_context("spawn")
        ) as pool:
            futures = [pool.submit(trial, base, source, b, phase) for b in SPECS]
            for f in futures:
                f.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("phase", choices=["first", "follow"])
    parser.add_argument("--live", action="store_true", required=True)
    args = parser.parse_args()
    run(args.base, args.source, args.phase)
