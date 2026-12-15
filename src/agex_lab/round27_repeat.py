"""Repeat Round 27 on the original revisions with a single spending ledger."""

import argparse
import fcntl
import shutil
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import round27
from .interfaces import freeze
from .pilot import load
from .round24 import Budget
from .runner import save

BLOCKS = ("b2", "b3")


def repeat_arm(base, block, model, policy):
    def shared_budget(_root, short, label):
        return Budget(base, short, f"{block}/{label}")

    class Observed(round27.ReviewProvider):
        async def stream(self, messages, tools, settings):
            if not self.meter.calls:
                # Check that the updated plan reaches the provider on a resume.
                waves = load(base / "waves.json")
                save(
                    base / self.meter.label / "context.json",
                    [
                        [name for name, head in wave.items() if head in repr(messages)]
                        for wave in waves
                    ],
                )
            async for event in super().stream(messages, tools, settings):
                yield event

    with (
        patch.object(round27, "Budget", shared_budget),
        patch.object(round27, "ReviewProvider", Observed),
    ):
        round27.run_arm(base / block, model, policy)


def repeat(base, live):
    round27.run(base, False)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if any(row["reserved"] for row in load(base / "ledger.json")):
            raise RuntimeError("Outstanding reservation")
        for block in BLOCKS:
            root = base / block
            root.mkdir(exist_ok=True)
            freeze(root / "waves.json", load(base / "waves.json"))
            if not (root / "source").exists():
                shutil.copytree(base / "source", root / "source")
        if live:
            with ProcessPoolExecutor(
                max_workers=4, mp_context=get_context("spawn")
            ) as pool:
                jobs = [
                    pool.submit(repeat_arm, base, block, model, policy)
                    for block in BLOCKS
                    for model in round27.SPECS
                    for policy in round27.POLICY
                ]
                for job in jobs:
                    job.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    repeat(args.directory, args.live)
