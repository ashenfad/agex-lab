"""Matched watch deliveries from one identical pre-transfer conversation."""

import argparse
import fcntl
import os
import random
import shutil
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agex.traces import AgexTraces
from nontainer import Store

from . import round28_readers as readers
from . import round30_world as world
from .commons import protocol
from .curator import HOME
from .ergonomics import sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round27 import CONTEXT_BYTES
from .round30 import TASKS
from .round30_models import Meter, Provider
from .round31 import CALLS, READERS
from .runner import save

MODES = ("diff", "additions", "snapshot")


def play(base, source, db, group, kind, live):
    block, model, arm = group
    task = "fresh" if kind == "fresh" else "returning"
    wave = 1 if kind == "initial" else 2
    prompt = dict(TASKS[task])[wave]
    label = f"read/{block}/{model}/{arm}-{kind}/{task}/{wave}"
    folder = base / label
    folder.mkdir(parents=True, exist_ok=False)
    waves = load(source / arm / "waves.json")
    mode = kind if kind in MODES else None
    with Store(db, traces={"agex": AgexTraces()}) as store:
        if kind == "initial":
            readers.move(store, waves[1], waves[0])
        if mode:
            readers.move(store, waves[0], waves[1])
            initial = base / f"read/{block}/{model}/{arm}-initial/returning/1"
            # The history fork for a later debrief needs both traces. Never
            # duplicate a result or charge for the shared initial turn.
            (folder.parent / "1").mkdir()
            shutil.copyfile(initial / "trace.json", folder.parent / "1/trace.json")
        meter = Meter(base, model, label)
        with (
            patch.object(readers, "world", world),
            patch.object(readers, "SPECS", READERS),
            patch.object(readers, "ReviewProvider", Provider),
        ):
            result = readers.reader_turn(
                store,
                load(source / "world" / f"profiles{wave}.json"),
                meter,
                task,
                wave,
                prompt,
                folder,
                live,
                True,
                max_steps=CALLS,
                change_mode=mode,
            )
        expected = waves[wave - 1]
        if (
            world.heads(store) != {s: expected[s] for s in world.PEERS}
            or store.repo.branches.get(HOME) != expected[HOME]
        ):
            raise RuntimeError("Changed source")
    save(folder / "result.json", result)
    print(label, result["status"], round(result["usd"], 5), flush=True)
    return result["status"] == "completed"


def trial(base, source, group, live):
    block, model, arm = group
    original = source / arm / "store"
    with TemporaryDirectory(dir=base) as tmp:
        seed = Path(tmp) / "initial"
        shutil.copytree(original, seed)
        success = play(base, source, seed, group, "initial", live)
        order = ["fresh", *MODES] if success else ["fresh"]
        random.Random(f"33/{block}/{model}/{arm}").shuffle(order)
        for kind in order:
            with TemporaryDirectory(dir=tmp) as scratch:
                db = Path(scratch) / "store"
                shutil.copytree(original if kind == "fresh" else seed, db)
                play(base, source, db, group, kind, live)


def run(base, source, *, live=False, blocks=2, workers=6):
    if os.getenv("NONTAINER_KV") or blocks < 1 or workers < 1:
        raise ValueError("Use disposable stores and positive sizes")
    if live and not load(source / "manifest.json")["live"]:
        raise ValueError("Expected a completed live source")
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (base / "read").exists():
            raise ValueError("Use a fresh trial directory")
        waves = load(source / "world/waves.json")
        for a in "DS":
            if not load(source / a / "outcome.json")["quiet"]:
                raise ValueError("Incomplete curator")
            for i, revision in enumerate(load(source / a / "waves.json")):
                revision.pop(HOME)
                if revision != waves[i]:
                    raise ValueError("Mismatched source world")
        freeze(
            base / "manifest.json",
            {
                "models": READERS,
                "source": str(source.resolve()),
                "live": live,
                "budget": TARGET,
                "blocks": blocks,
                "sdk": sdk(),
                "agex": version("agex"),
                "max_steps": CALLS,
                "context_bytes": CONTEXT_BYTES,
                "modes": MODES,
                "sources": {a: load(source / a / "waves.json") for a in "DS"},
                "profiles": load(source / "world/profiles1.json"),
                "tasks": {k: TASKS[k] for k in ("returning", "fresh")},
                "code": protocol(
                    [
                        "round33",
                        "round28_readers",
                        "round30",
                        "round30_models",
                        "round31",
                        "round24",
                        "round27",
                        "runner",
                    ]
                ),
            },
        )
        if load(source / "world/profiles1.json") != load(
            source / "world/profiles2.json"
        ):
            raise ValueError("Expected frozen profiles")
        groups = [
            (b, m, a) for b in range(1, blocks + 1) for m in READERS for a in "DS"
        ]
        random.Random(33).shuffle(groups)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            jobs = [pool.submit(trial, base, source, g, live) for g in groups]
            for job in jobs:
                job.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--workers", type=int, default=6)
    run(**vars(parser.parse_args()))
