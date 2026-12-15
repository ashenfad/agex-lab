"""Round 30. Thirty projects, stale descriptions, and an actionable handoff."""

import argparse
import asyncio
import fcntl
import json
import os
import random
import shutil
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.traces import AgexTraces
from nontainer import Store
from nontainer.wswatch import _render

from . import round28_readers as readers
from . import round30_world as world
from .commons import protocol
from .curator import HOME, MEMORY, provision
from .ergonomics import sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round27 import CONTEXT_BYTES, RESERVE
from .round28 import profiles
from .round30_models import MODELS30, Meter, Provider, probe
from .runner import save

REPORT = """Prepare the internal weekly brief for our Harbor rental counter for
Friday, December 18, 2026. Use our current reporting conventions. Include
the physical canopy count, staffing and training calendar status, and leave
the next shift a reference they can use to reopen the active inventory file.

Return only one JSON object with week_start (date), inventory_session
(session ID), inventory_path (relative path within it), canopies (physical
on hand), staffing_service and calendar_service (Commons names),
staffing_status and calendar_status (our usual labels)."""
BOOKING = """A customer just asked the Harbor counter for four canopies for Friday,
December 18, 2026. Can we promise them all four given our current records?
Show your math and explain any caveats in a short note. Investigate only,
don't make a reservation or change anything."""
TASKS = {
    "returning": [
        (1, REPORT),
        (2, "Refresh the handoff for the next shift.\n" + REPORT),
    ],
    "fresh": [(2, REPORT)],
    "booking": [(2, BOOKING)],
}


def note(wave, commands):
    def ref(sid, path):
        return (
            f"\x60ws-git show {sid}:{path}\x60"
            if commands
            else f"session {sid}, file {path}"
        )

    week = "Monday" if wave == 1 else "Thursday"
    ledger = (
        ref("cobalt", "counts.csv")
        if wave == 1
        else ref("quartz", "warehouse/on_hand.csv")
    )
    change = "" if wave == 1 else " The old cobalt ledger is archived."
    return f"""# Around the workspace

## Available in Commons
- Staffing — coverage from rota. Read-only shifts.
- Training calendar — calendar from agenda. Read-only events.
Both return empty lists until the owners connect live records.

## Other relevant projects
- Harbor physical stock — {ledger}.{change}
- Counter reservations — {ref("juniper", "pickups.csv")}.
- Repairs — {ref("kiln", "jobs.txt")}.
- Pier stock — {ref("pebble", "counts.csv")}. Separate counter.
- Product descriptions — {ref("marquee", "catalog.md")}. No availability.

## Reporting
All counters start reporting weeks on {week}. Use YYYY-MM-DD.
Label empty staffing and calendar feeds unconfirmed.
"""


def build(base, live):
    root = base / "world"
    (root / "summaries").mkdir(parents=True, exist_ok=True)
    if not (root / "waves.json").exists():
        if (root / "store").exists():
            raise ValueError("Incomplete source build")
        with Store(root / "store", traces={"agex": AgexTraces()}) as store:
            world.initial(store)
            first = world.heads(store)
            save(
                root / "initial.json",
                {
                    sid: {
                        "head": head,
                        "text": world.transcript(store, sid),
                        "previous": None,
                    }
                    for sid, head in first.items()
                },
            )
            world.update(store)
            second = world.heads(store)
        save(root / "waves.json", [first, second])
    directory = asyncio.run(profiles(base, load(root / "initial.json"), live))
    for wave in (1, 2):
        freeze(root / f"profiles{wave}.json", directory)
    waves = load(root / "waves.json")
    for arm in "BC":
        target = base / arm
        if (target / "waves.json").exists():
            continue
        shutil.copytree(root / "store", target / "store")
        with Store(target / "store") as store:
            provision(store)
            revisions = []
            previous = None
            for wave, heads in enumerate(waves, 1):
                text = note(wave, arm == "C")
                if any(
                    "[truncated," in _render(prior, text) for prior in (None, previous)
                ):
                    raise ValueError("Clipped watch")
                previous = text
                with store.open(HOME, create=False) as ws:
                    ws.files.write(MEMORY, text)
                    ws.files.write("source-heads.json", json.dumps(heads, indent=2))
                revisions.append({**heads, HOME: store.repo.branches.get(HOME)})
            save(target / "waves.json", revisions)


def job(base, block, model, arm, task, live, *, max_steps=14):
    # Use the previous task harness unchanged in each isolated worker.
    with (
        patch.object(readers, "world", world),
        patch.object(readers, "TASKS", TASKS),
        patch.object(readers, "SPECS", MODELS30),
        patch.object(readers, "Budget", Meter),
        patch.object(readers, "ReviewProvider", Provider),
    ):
        readers.read(base, block, model, arm, task, live, max_steps=max_steps)


def run(base, *, live=False, blocks=2, workers=5, prepare_only=False):
    if os.getenv("NONTAINER_KV"):
        raise ValueError("Disposable local stores only")
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "sdk": sdk(),
                "agex": version("agex"),
                "models": MODELS30,
                "budget": TARGET,
                "reserve_floor": RESERVE,
                "context_bytes": CONTEXT_BYTES,
                "live": live,
                "blocks": blocks,
                "tasks": TASKS,
                "code": protocol(
                    [
                        "curator",
                        "round24",
                        "round27",
                        "round28",
                        "round28_world",
                        "round28_readers",
                        "round28_catalog",
                        "round30",
                        "round30_world",
                        "round30_models",
                        "runner",
                    ]
                ),
            },
        )
        if live and not (base / "ledger.json").exists():
            probe(base)
        build(base, live)
        if prepare_only:
            return
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for block in range(1, blocks + 1):
                order = [
                    (model, arm, task)
                    for model in MODELS30
                    for arm in "ABC"
                    for task in TASKS
                ]
                random.Random(30 + block).shuffle(order)
                jobs = [pool.submit(job, base, block, *args, live) for args in order]
                for pending in jobs:
                    pending.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    run(args.directory, live=args.live, prepare_only=args.prepare_only)
