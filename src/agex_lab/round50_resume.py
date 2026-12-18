"""Recover the rate-limited Sol pair once, retaining the full failed hold."""

import argparse
import asyncio
import fcntl
import time
from pathlib import Path
from unittest.mock import patch

from . import round48
from .commons import protocol
from .interfaces import freeze
from .pilot import load
from .round45 import TARGET
from .round50 import plan, series

LABEL = "sol/wake/board/dashboard"


def split(ledger, start, turn):
    failed = [r for r in ledger[:start] if r["label"] == LABEL]
    if (
        not failed
        or not failed[-1]["reserved"]
        or any(r["reserved"] for r in failed[:-1])
        or sum(r["usd"] for r in ledger) > TARGET
        or turn["status"] != "interrupted"
        or "provider failed (429)" not in turn["error"]
        or turn["calls"] != len(failed) - 1
        or abs(sum(r["usd"] for r in failed[:-1]) - turn["usd"]) > 1e-7
    ):
        raise ValueError("Unexpected interruption")
    return failed, [
        r for i, r in enumerate(ledger) if i >= start or r["label"] != LABEL
    ]


def resume(base, source):
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", plan(source))
        ledger = load(base / "ledger.json")
        folder = base / LABEL
        archive = base / "interrupted" / LABEL
        failed, rest = split(ledger, len(ledger), load(folder / "turn.json"))
        if any(r["reserved"] or r["label"].startswith("sol/wake/") for r in rest):
            raise ValueError("Another attempt in flight")
        freeze(
            base / "resume.json",
            {"start": len(ledger), "code": protocol(["round50_resume"])},
        )
        archive.parent.mkdir(parents=True, exist_ok=True)
        folder.rename(archive)

        class Paced(round48.Observed):
            first = None

            def _max_cost(self, inputs):
                # Same frozen wake history in both arms. Reserve twice its
                # measured tokens, plus framing/note and every added byte.
                if self.first is None:
                    self.first = inputs
                bound = (
                    2 * failed[0]["input_tokens"] + 20_000 + max(0, inputs - self.first)
                )
                return super()._max_cost(min(inputs, bound))

            async def stream(self, messages, tools, settings):
                await asyncio.sleep(
                    max(0, getattr(self, "pending", 0) - time.monotonic())
                )
                self.pending = time.monotonic() + 8
                async for event in super().stream(messages, tools, settings):
                    yield event

        with patch.object(round48, "Observed", Paced):
            series(base, source, "sol", "wake")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--live", action="store_true", required=True)
    args = parser.parse_args()
    resume(args.base, args.source)
