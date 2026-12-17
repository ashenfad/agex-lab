"""Paired DeepSeek file-tool naming trials, drawing from the main R48 ledger."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from nontainer.adapters.render import toolkit_instructions
from nontainer.adapters.tools import Toolset

from .commons import protocol
from .ergonomics import EXTRA
from .interfaces import freeze
from .pilot import load
from .round45 import SPECS, manifest
from .round48 import CHANNELS, MODES, checkpoint
from .runner import MODELS
from .worlds.rental import world

NAMES = {"file_write": "write_file", "file_edit": "edit_file"}


def renamed(text):
    for old, new in NAMES.items():
        text = text.replace(old, new)
    return text


class VerbFirst(Toolset):
    def tools(self):
        return [
            replace(t, name=renamed(t.name), description=renamed(t.description))
            for t in super().tools()
        ]


@contextmanager
def variant():
    # Only in the replay worker. Leave existing conversation history intact.
    def instructions(*args, **kwargs):
        return renamed(toolkit_instructions(*args, **kwargs))

    with (
        patch.object(world, "Toolset", VerbFirst),
        patch("agex.agent.toolkit_instructions", instructions),
        patch.dict(MODELS, SPECS),
        patch.dict(EXTRA, SPECS),
    ):
        yield


def pairs(base, source):
    """Each replay gets the original incoming note, never another replay's."""
    for channel in CHANNELS:
        root = base / "deepseek" / channel
        yield source / "board/deepseek/deepseek/follow", root / "stock"
        for mode in MODES:
            yield root / "stock", root / mode / "book"
            yield root / mode / "book", root / mode / "dashboard"


def trial(base, parent, canonical):
    original = load(canonical / "result.json")
    if original["parent"] != load(parent / "result.json")["snapshot"]:
        raise ValueError("Different incoming workspace")
    with variant():
        checkpoint(
            base,
            parent,
            base / "renamed" / canonical.relative_to(base),
            "deepseek",
            original["channel"],
            original["stage"],
            original["mode"],
        )


def run(base, source):
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan = load(base / "manifest.json")
        current = manifest(True)
        current["code"].update(protocol(["round48", "round46", "communication"]))
        if any(
            plan[key] != current[key]
            for key in ("code", "sdk", "agex", "target", "models")
        ):
            raise ValueError("Main experiment changed")
        freeze(base / "names.json", {"mapping": NAMES, "code": protocol(["round48b"])})
        with ProcessPoolExecutor(
            max_workers=4, mp_context=get_context("spawn")
        ) as pool:
            futures = [
                pool.submit(trial, base, parent, canonical)
                for parent, canonical in pairs(base, source)
                if (canonical / "result.json").exists()
            ]
            for future in futures:
                future.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--live", action="store_true", required=True)
    args = parser.parse_args()
    run(args.base, args.source)
