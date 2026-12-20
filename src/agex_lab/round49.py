"""Repeat the two incomplete Round 48 handoffs with one optional board reply."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from .commons import protocol
from .ergonomics import EXTRA
from .interfaces import freeze
from .native_workplace import http
from .pilot import load
from .round45 import SPECS, manifest
from .round48 import (
    BOARD,
    HOME,
    LIMIT,
    MODES,
    REVIEW,
    STOCK,
    execute,
    guidance,
    notes,
    triggers,
)
from .runner import MODELS, save
from .worlds.rental.world import RentalWorld
from .worlds.snapshots import restore, seal, verify

ARMS = ("original", "brief")
BRIEF = (
    "Staging acceptance brief for daily operations. For the selected day, "
    "GET /api/dashboard must include the live booking desk staging list "
    'under the key "stage". For example, if the booking desk returns '
    '["sample-id"], the dashboard export includes "stage": ["sample-id"]. '
    "Use [] when empty. Show those IDs on the existing date-sensitive page. "
    'Keep all prior outputs including "short" unchanged.'
)
REPLY = {"author": STOCK, "reply_to": 6, "text": BRIEF}


def parent(source, mode):
    return source / "deepseek" / "board" / mode / "book"


def plan(source):
    data = manifest(True)
    data["code"].update(protocol(["round46", "round48", "round49", "communication"]))
    data.update(
        steps=LIMIT,
        review=REVIEW,
        guidance=guidance("board", 2),
        reply=REPLY,
        arms=ARMS,
        sources={},
    )
    for mode in MODES:
        root = parent(source, mode)
        src = load(root / "result.json")
        if (
            (src["stage"], src["channel"], src["mode"], src["model"])
            != (1, "board", mode, "deepseek")
            or not src["trigger"]
            or triggers(src["before"], src["after"], 1) != src["trigger"]
        ):
            raise ValueError("Missing approved booking handoff")
        data["sources"][mode] = verify(root / "world", src["snapshot"])
    return data


def incoming(state, arm):
    data = deepcopy(state["databases"])
    posts = data[BOARD]
    if (
        arm not in ARMS
        or set(posts) != {str(i) for i in range(1, 8)}
        or posts["7"].get("reply_to") != 6
    ):
        raise ValueError("Expected the original seven-post discussion")
    if arm == "brief":
        posts["8"] = dict(REPLY, id="8")
    return data


def prepare(world, arm):
    expected = incoming(world.state, arm)
    if arm == "brief":
        # Simulate a stock-owner follow-up in this disposable copy only.
        with world.session(BOARD) as (_, app, *_):
            response = http(app, "/api/posts", REPLY)
        if response != {"status": 201, "body": dict(REPLY, id=8)}:
            raise ValueError("Unexpected board reply")
    if world.state["databases"] != expected:
        raise ValueError("Unexpected input data")
    world.access.clear()


def trial(base, source, model, mode, arm, provider=None):
    src = parent(source, mode)
    previous = load(src / "result.json")
    folder = base / model / mode / arm / "dashboard"
    identity = {
        "model": model,
        "mode": mode,
        "arm": arm,
        "parent": previous["snapshot"],
    }
    if (folder / "result.json").exists():
        result = load(folder / "result.json")
        if any(result[k] != v for k, v in identity.items()):
            raise ValueError("Different trial")
        verify(folder / "world", result["snapshot"])
        return
    folder.mkdir(parents=True)
    scratch = folder / "work"
    state = restore(src / "world", scratch, identity["parent"])
    with closing(RentalWorld(scratch, state)) as world:

        def heads():
            return {s: world.store.repo.branches.get(s) for s in state["directory"]}

        prepare(world, arm)
        world.check_history()
        if heads() != previous["heads"] or notes(world) != previous["after"]:
            raise ValueError("Changed input files or inbox")
        with patch.dict(MODELS, SPECS), patch.dict(EXTRA, SPECS):
            result = execute(base, folder, world, model, "board", 2, mode, provider)
        world.check_history()
        result.update(identity, heads=heads())
        if any(
            result["heads"][s] != h for s, h in previous["heads"].items() if s != HOME
        ):
            raise ValueError("Changed another session")
    result["snapshot"] = seal(scratch, state)
    scratch.rename(folder / "world")
    save(folder / "result.json", result)
    print(
        folder, result["status"], result["calls"], round(result["usd"], 4), flush=True
    )


def series(base, source, model, mode):
    # Balance the arm order across both models and handoff modes.
    arms = ARMS if (model == "sol") == (mode == "manual") else ARMS[::-1]
    for arm in arms:
        trial(base, source, model, mode, arm)


def run(base, source):
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", plan(source))
        with ProcessPoolExecutor(
            max_workers=4, mp_context=get_context("spawn")
        ) as pool:
            futures = [
                pool.submit(series, base, source, model, mode)
                for model in SPECS
                for mode in MODES
            ]
            for f in futures:
                f.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--live", action="store_true", required=True)
    args = parser.parse_args()
    run(args.base, args.source)
