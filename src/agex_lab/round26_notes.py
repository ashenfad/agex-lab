"""Explicit note requests after the discretionary advertising check."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from .commons import protocol
from .interfaces import freeze
from .round24 import MODELS24
from .round26_owners import GUIDE, locked, owner_turn
from .workplace import OWNERS
from .workplace_trial import tree_at

REQUEST = """Please leave a short shared/NAME/ABOUT.md so that other sessions of mine can discover this project and know what to ask you for. Choose a useful name. Describe the app and the data it manages. Write only that note. Don't expose any records, service routes or library code, or change the app."""


def notes(base, live):
    with (
        locked(base, live),
        ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as pool,
    ):
        freeze(
            base / "notes.json",
            {"request": REQUEST, "code": protocol(["round26_notes"])},
        )
        pending = []
        for model in MODELS24:
            for role in OWNERS:
                parent = base / model / "owner" / role
                if any(n.startswith("shared/") for n in tree_at(parent / "build")):
                    continue
                if (parent / "natural" / "result.json").exists():
                    continue
                job = f"{model}/owner/{role}/natural"
                pending.append(
                    pool.submit(
                        owner_turn, base, job, live, guide=GUIDE, override=REQUEST
                    )
                )
        for f in pending:
            f.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    notes(args.base, args.live)
