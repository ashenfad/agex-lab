"""Matched long-turn readers and scheduled curators over a frozen Round 30 world."""

import argparse
import fcntl
import os
import random
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.traces import AgexTraces
from nontainer import Store

from . import round30
from . import round30_world as world
from .commons import protocol
from .curator import HOME, INSTRUCTIONS, provision
from .ergonomics import EXTRA, sdk
from .interfaces import freeze
from .pilot import load
from .round24 import RESERVE, TARGET
from .round27 import CONTEXT_BYTES, observe, tick
from .round28 import scripted_review
from .round28_catalog import CatalogCurator
from .round28_readers import move
from .round30_models import MODELS30, Meter, Provider
from .runner import MODELS, save

CURATORS = {"D": "deepseek", "S": "sol"}
READERS = {name: MODELS30[name] for name in CURATORS.values()}
CALLS = 40
RECIPE = (
    INSTRUCTIONS.replace(
        "Cite the source session, commit and run.",
        "Name source sessions. The host records reviewed revisions separately.",
    )
    + """
Keep a short Around the workspace overview under 1600 characters. Distinguish
'Available in Commons' (verified contribution names, owners and limitations)
from 'Other relevant projects' (session-local files). Write file references
as runnable `ws-git show SESSION:PATH` commands using the current owner's ID.
Include a short Reporting section for shared conventions. Prioritize the
rental counters' current operations. Omit changing figures, hashes, run IDs
and references to old owners as active sources. Check ws-commons ls.
Batch the given worktree commands and inspect multiple files per call.
"""
)


def curate(base, arm, live, max_steps):
    root = base / arm
    if (root / "outcome.json").exists():
        return load(root / "outcome.json")
    waves = load(base / "world/waves.json")
    model = CURATORS[arm]
    revisions = []
    db = root / "store"
    if not db.exists():
        shutil.copytree(base / "world/store", db)
        with Store(db) as store:
            move(store, waves[1], waves[0])
            provision(store)
            with store.open(HOME) as ws:
                ws.files.write("instructions.md", RECIPE)
    with Store(db, traces={"agex": AgexTraces()}) as store:
        for wave, heads in enumerate(waves, 1):
            folder = root / str(wave)
            profiles = load(base / "world" / f"profiles{wave}.json")
            curator = CatalogCurator(store, profiles, model=READERS[model])
            if not (folder / "result.json").exists():
                folder.mkdir()
                previous = waves[0] if wave == 2 else {}
                if previous:
                    move(store, previous, heads)
                plan = {s: h for s, h in heads.items() if previous.get(s) != h}
                if not tick(curator):
                    raise RuntimeError("Missing scheduled review")
                meter = Meter(base, model, f"curate/{arm}/{wave}")
                reviewed, error = [], None
                start = time.monotonic()
                with patch.dict(MODELS, READERS), patch.dict(EXTRA, READERS):
                    provider = (
                        Provider(meter)
                        if live
                        else scripted_review(plan, previous, wave)
                    )
                    try:
                        reviewed = curator.review(
                            lambda _, provider=provider: provider, max_steps=max_steps
                        )
                    except Exception as exc:  # noqa: BLE001 - retain failed attempts
                        error = f"{type(exc).__name__}: {str(exc)[:300]}"
                seconds = round(time.monotonic() - start, 2)
                files = observe(store, folder)
                if world.heads(store) != heads:
                    raise RuntimeError("Changed source world")
                save(
                    folder / "result.json",
                    {
                        "error": error,
                        "reviewed": reviewed,
                        "expected": sorted(plan),
                        "files": files,
                        "revision": store.repo.branches.get(HOME),
                        "seconds": seconds,
                        "calls": len(meter.calls),
                        "usd": sum(r["usd"] for r in meter.calls),
                    },
                )
            result = load(folder / "result.json")
            print(
                arm,
                wave,
                result["calls"],
                len(result["reviewed"]),
                result["error"],
                flush=True,
            )
            if result["error"] or sorted(result["reviewed"]) != result["expected"]:
                break
            revisions.append({**heads, HOME: result["revision"]})
        quiet = len(revisions) == 2 and not tick(curator)
    if quiet:
        save(root / "waves.json", revisions)
    outcome = {"complete": len(revisions), "quiet": quiet}
    save(root / "outcome.json", outcome)
    return outcome


def run(
    base,
    *,
    source=None,
    live=False,
    stage="curate",
    max_steps=CALLS,
    blocks=2,
    workers=4,
    arms="ACDS",
):
    if os.getenv("NONTAINER_KV") or max_steps < 1 or blocks < 1:
        raise ValueError("Use disposable local stores and positive limits")
    if live and not source:
        raise ValueError("Supply the frozen Round 30 directory")
    if not arms or set(arms) - set("ACDS") or len(set(arms)) != len(arms):
        raise ValueError("Select distinct A, C, D or S arms")
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "live": live,
                "source": str(source.resolve()) if source else None,
                "sdk": sdk(),
                "agex": version("agex"),
                "models": READERS,
                "curators": CURATORS,
                "budget": TARGET,
                "reserve_floor": RESERVE,
                "context_bytes": CONTEXT_BYTES,
                "max_steps": max_steps,
                "blocks": blocks,
                "tasks": round30.TASKS,
                "recipe": RECIPE,
                "code": protocol(
                    [
                        "curator",
                        "round24",
                        "round27",
                        "round28",
                        "round28_catalog",
                        "round28_readers",
                        "round30",
                        "round30_world",
                        "round30_models",
                        "round31",
                        "runner",
                    ]
                ),
            },
        )
        if source:
            for name in ("world", "C"):
                if not (base / name).exists():
                    shutil.copytree(source / name, base / name)
                for f in (
                    ["waves.json", "profiles1.json", "profiles2.json"]
                    if name == "world"
                    else ["waves.json"]
                ):
                    if load(base / name / f) != load(source / name / f):
                        raise ValueError("Source changed")
        else:
            round30.build(base, False)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            if stage == "curate":
                futures = [
                    pool.submit(curate, base, arm, live, max_steps) for arm in CURATORS
                ]
            elif stage == "read":
                for arm in set(arms) & CURATORS.keys():
                    if not load(base / arm / "outcome.json")["quiet"]:
                        raise ValueError(
                            f"{arm} did not finish. Select eligible arms explicitly."
                        )
                freeze(base / "arms.json", arms)
                order = [
                    (b, m, a, t)
                    for b in range(1, blocks + 1)
                    for m in READERS
                    for a in arms
                    for t in round30.TASKS
                ]
                random.Random(31).shuffle(order)
                futures = [
                    pool.submit(round30.job, base, *job, live, max_steps=max_steps)
                    for job in order
                ]
            else:
                raise ValueError(stage)
            for future in futures:
                future.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("stage", choices=["curate", "read"])
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--source", type=Path)
    parser.add_argument("--max-steps", type=int, default=CALLS)
    parser.add_argument("--arms", default="ACDS")
    run(**vars(parser.parse_args()))
