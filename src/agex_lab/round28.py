"""Round 28. Reuse one synthetic world for scheduled curation and reader trials."""

import argparse
import asyncio
import fcntl
import json
import os
import random
import shutil
import tomllib
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.providers.scripted import ScriptedProvider
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.conformance.corpus import says

from . import round28_world as world
from .commons import protocol
from .curator import HOME, INSTRUCTIONS, MEMORY, provision
from .ergonomics import EXTRA, sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round27 import (
    CONTEXT_BYTES,
    RESERVE,
    SPECS,
    Budget,
    ReviewProvider,
    command,
    observe,
    tick,
)
from .round28_catalog import CatalogCurator, summarize
from .round28_readers import TASKS, read, score
from .runner import MODELS, Live, save

STAGES = ("world", "curate", "read", "grade")


async def profiles(base, inputs, live):
    """Refresh only changed sessions, once per wave. All arms share each result."""
    limit = asyncio.Semaphore(3)

    async def one(sid, row):
        async with limit:
            path = base / "world" / "summaries" / f"{sid}-{row['head']}.json"
            if path.exists():
                return load(path)
            if live:
                provider = Live(Budget(base, "luna", f"summary/{sid}/{row['head']}"))
            else:
                provider = ScriptedProvider(
                    [says(json.dumps({"title": sid, "description": "Test project."}))]
                )
            pair = await summarize(row["previous"], row["text"], provider)
            save(path, pair)
            return pair

    with patch.dict(MODELS, SPECS), patch.dict(EXTRA, SPECS):
        results = await asyncio.gather(*(one(k, v) for k, v in inputs.items()))
    return dict(zip(inputs, results, strict=True))


def build(base, live):
    folder = base / "world"
    (folder / "summaries").mkdir(parents=True, exist_ok=True)
    if not (folder / "waves.json").exists():
        with Store(folder / "store", traces={"agex": AgexTraces()}) as store:
            waves = []
            for step in (world.initial, world.update):
                step(store)
                heads = world.heads(store)
                changed = {
                    sid: {"head": head, "text": world.transcript(store, sid)}
                    for sid, head in heads.items()
                    if not waves or waves[-1][sid] != head
                }
                waves.append(heads)
                save(folder / f"changes{len(waves)}.json", changed)
        save(folder / "waves.json", waves)
    catalog = {}
    for wave in (1, 2):
        changes = load(folder / f"changes{wave}.json")
        inputs = {k: {**v, "previous": catalog.get(k)} for k, v in changes.items()}
        catalog.update(asyncio.run(profiles(base, inputs, live)))
        freeze(folder / f"profiles{wave}.json", catalog)
        print("directory", wave, len(changes), "generated", flush=True)


def scripted_review(plan, previous, wave):
    commands = ["ws-sessions directory", "ws-commons ls --json"]
    for name, head in plan.items():
        since = f" --since {name}@{previous[name]}" if previous else ""
        commands.append(
            f"ws-git worktree add --trace{since} review/{name} {name}@{head}"
        )
    commands.append(f"echo 'Offline {wave}' >> {MEMORY}")
    return ScriptedProvider(
        [command(" && ".join(commands)), says(json.dumps(sorted(plan)))]
    )


def curate(base, arm, recipe, live):
    root = base / arm
    if (root / "waves.json").exists():
        return
    waves = load(base / "world/waves.json")
    db = root / "store"
    if not db.exists():
        shutil.copytree(base / "world/store", db)
        with Store(db) as store:
            world.select(store, waves[1], waves[0])
            provision(store)
            with store.open(HOME) as ws:
                ws.files.write(
                    "instructions.md",
                    INSTRUCTIONS
                    + "\n"
                    + recipe["common"]
                    + recipe[arm]["instructions"],
                )
    revisions = []
    with Store(db, traces={"agex": AgexTraces()}) as store:
        for wave, heads in enumerate(waves, 1):
            folder = root / str(wave)
            if not (folder / "result.json").exists():
                folder.mkdir(exist_ok=False)
                previous = waves[0] if wave == 2 else {}
                if previous:
                    world.select(store, previous, heads)
                plan = {k: v for k, v in heads.items() if previous.get(k) != v}
                catalog = load(base / "world" / f"profiles{wave}.json")
                curator = CatalogCurator(store, catalog, model=SPECS["sol"])
                if not tick(curator):
                    raise RuntimeError("Missing scheduled review")
                meter = Budget(base, "sol", f"curate/{arm}/{wave}")
                reviewed, error = [], None
                try:
                    with patch.dict(MODELS, SPECS), patch.dict(EXTRA, SPECS):
                        provider = (
                            ReviewProvider(meter)
                            if live
                            else scripted_review(plan, previous, wave)
                        )
                        reviewed = curator.review(lambda _, provider=provider: provider)
                except Exception as exc:  # noqa: BLE001 - preserve failed curator attempts
                    error = f"{type(exc).__name__}: {str(exc)[:400]}"
                files = observe(store, folder)
                result = {
                    "error": error,
                    "reviewed": reviewed,
                    "expected": sorted(plan),
                    "files": files,
                    "revision": store.repo.branches.get(HOME),
                    "usd": sum(r["usd"] for r in meter.calls),
                }
                save(folder / "result.json", result)
                print(
                    "review",
                    arm,
                    wave,
                    reviewed,
                    error,
                    round(result["usd"], 5),
                    flush=True,
                )
            result = load(folder / "result.json")
            if result["error"] or sorted(result["reviewed"]) != result["expected"]:
                raise RuntimeError(f"Incomplete review in {folder}")
            revisions.append({**heads, HOME: result["revision"]})
        if world.heads(store) != waves[1]:
            raise RuntimeError("Changed source world")
    save(root / "waves.json", revisions)


def run_stage(base, stage, recipe, live, blocks, workers):
    if stage == "world":
        build(base, live)
    if stage == "curate":
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            jobs = [pool.submit(curate, base, arm, recipe, live) for arm in ("B", "C")]
            for job in jobs:
                job.result()
    if stage == "read":
        for arm in ("B", "C"):
            if not (base / arm / "waves.json").exists():
                raise ValueError("Complete both recipes first")
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for block in range(1, blocks + 1):
                order = [
                    (model, arm, task)
                    for model in SPECS
                    for arm in "ABC"
                    for task in TASKS
                ]
                random.Random(28 + block).shuffle(order)
                jobs = [pool.submit(read, base, block, *args, live) for args in order]
                for job in jobs:
                    job.result()
    if stage == "grade":
        rows = [
            score(p.parent) for p in sorted(base.glob("read/*/*/*/*/*/result.json"))
        ]
        save(base / "scores.json", rows)
        print(len(rows), "reader turns")
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    print("USD including reserves", round(sum(r["usd"] for r in ledger), 6), flush=True)


def run(base, stages, config, *, live=False, blocks=2, workers=3):
    if os.getenv("NONTAINER_KV"):
        raise ValueError("Use disposable local stores only")
    recipe = tomllib.loads(config.read_text())
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "live": live,
                "models": SPECS,
                "budget": TARGET,
                "reserve_floor": RESERVE,
                "context_bytes": CONTEXT_BYTES,
                "blocks": blocks,
                "config": recipe,
                "agex": version("agex"),
                "sdk": sdk(),
                "code": protocol(
                    [
                        "curator",
                        "runner",
                        "round24",
                        "round27",
                        "round28",
                        "round28_world",
                        "round28_readers",
                        "round28_catalog",
                    ]
                ),
            },
        )
        for stage in stages:
            run_stage(base, stage, recipe, live, blocks, workers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--stage", choices=STAGES)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--config", type=Path, default=Path("experiments/round28.toml"))
    args = parser.parse_args()
    run(
        args.directory,
        [args.stage] if args.stage else STAGES,
        args.config,
        live=args.live,
    )
