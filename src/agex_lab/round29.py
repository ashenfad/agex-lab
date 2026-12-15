"""Round 29. Replay the frozen Round 28 world with four memory presentations."""

import argparse
import fcntl
import os
import random
import re
import shutil
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from nontainer import Ref, Store
from nontainer.wswatch import _render

from . import round28_readers as readers
from . import round28_world as world
from .commons import protocol
from .curator import HOME, MEMORY, provision
from .ergonomics import sdk
from .interfaces import digest, freeze
from .pilot import load
from .round24 import TARGET
from .round27 import CONTEXT_BYTES, RESERVE, SPECS
from .runner import save

# Module hashes from the original Round 28 manifest, verified at 8ba7945.
# Accept the entire set together, never a mix of old and current modules.
ROUND28_CODE = {
    "curator": "c787e8c7686bff5460b7372dfa4e16d13467595af97dc4268a43234a624a9ebc",
    "runner": "3376089b140d265988e9afe6e1c6f6e9f52ea3044db8ff506270c984a1d54a77",
    "round24": "c19c0a06a3050996d592cab73f76ce0e4818070a7ddbcbc6bcb43d24c49cf066",
    "round27": "0c0f33a6d096c6ddf7110918bc699262807281a03e2279a606a6a5bd44380318",
    "round28": "8a99dffade84395ccb3b439fe5a02e010e9cb7ce03822a3fffafa6aec156e7cf",
    "round28_world": "23fa8db1516250674f6ae1f8bf4279ed5511cdc190ca600df3776ddcfc00aee7",
    "round28_readers": "c6939ee276838ca6b87d4d99cd98d67fb675ee36788299f9b0cd47a779168065",
    "round28_catalog": "d89b9b259df43750505762d3587ea5b0e1c87854856d0bc1f7c316e4041a2a9d",
}


DASHBOARD = """I'd like a dashboard that automatically updates with staffing, calendar
events and inventory. Investigate what's available and tell me what we need to
do to make that possible. Keep it to a short feasibility note with specific
sources and next steps. Don't build it or change anything yet."""
TASKS = {
    "fresh": readers.TASKS["fresh"],
    "returning": readers.TASKS["returning"],
    "dashboard": [(2, DASHBOARD)],
}
HEADINGS = ("## Available in Commons\n", "## Local work: ask owners, not Commons\n")
CITATION = re.compile(r" \[[a-z]+@[a-f0-9]+ run [^\]\n]+\]")
SOURCES = "shared/memory/SOURCES.md"


def presentations(original):
    if not CITATION.search(original) or any(original.count(h) != 1 for h in HEADINGS):
        raise ValueError("Expected the annotated, grouped Round 28 overview")
    grouped = (
        CITATION.sub("", original).rstrip()
        + "\n\nSources in /commons/memory/SOURCES.md\n"
    )
    flat = grouped
    for heading in HEADINGS:
        flat = flat.replace(heading, "")
    return {"B": original, "C": flat, "D": grouped}


def prepare(source, base):
    waves = load(source / "world/waves.json")
    notes = [(source / "C" / str(i) / "memory.md").read_text() for i in (1, 2)]
    variants = list(map(presentations, notes))
    for arm in "ABCD":
        root = base / ("world" if arm == "A" else arm)
        db = root / "store"
        if not db.exists():
            shutil.copytree(source / "world/store", db)
            if arm != "A":
                with Store(db) as store:
                    provision(store)
                    revisions = []
                    for i, heads in enumerate(waves):
                        with store.open(HOME, create=False) as ws:
                            ws.files.write(MEMORY, variants[i][arm])
                            if arm in "CD":
                                ws.files.write(SOURCES, notes[i])
                        revisions.append({**heads, HOME: store.repo.branches.get(HOME)})
                save(root / "waves.json", revisions)
        if arm == "A":
            freeze(root / "waves.json", waves)
            for wave in (1, 2):
                path = f"profiles{wave}.json"
                freeze(root / path, load(source / "world" / path))
        previous = None
        with Store(db) as store:
            if world.heads(store) != waves[1]:
                raise ValueError("Mismatched project heads")
            refs = load(root / "waves.json")
            if len(refs) != 2:
                raise ValueError("Expected two waves")
            if arm == "A":
                if store.exists(HOME):
                    raise ValueError("Unexpected baseline memory")
                continue
            # Check the actual stored revisions without moving the live heads.
            for i, rev in enumerate(refs):
                if {k: rev[k] for k in world.PEERS} != waves[i]:
                    raise ValueError("Mismatched world")
                with store.resolve(Ref(HOME, rev[HOME])) as ws:
                    memory = ws.files.read(MEMORY).decode()
                    if memory != variants[i][arm]:
                        raise ValueError("Mismatched memory")
                    if ws.files.exists(SOURCES) != (arm in "CD"):
                        raise ValueError("Unexpected sources")
                    if arm in "CD" and ws.files.read(SOURCES).decode() != notes[i]:
                        raise ValueError("Mismatched sources")
                    for baseline in (None, previous):
                        if "[truncated," in _render(baseline, memory):
                            raise ValueError("Clipped watch")
                    print(
                        arm,
                        i + 1,
                        len(memory),
                        "characters",
                        len(_render(previous, memory)),
                        "delivered",
                    )
                    previous = memory


def job(base, block, model, arm, task, live):
    # Keep the original protocol byte-identical for the Round 28 replay.
    with patch.dict(readers.TASKS, TASKS):
        readers.read(base, block, model, arm, task, live)


def run(source, base, *, live=False, blocks=2, workers=5, prepare_only=False):
    if os.getenv("NONTAINER_KV"):
        raise ValueError("Disposable local stores only")
    old = load(source / "manifest.json")
    if old["sdk"] != sdk() or old["agex"] != version("agex") or old["models"] != SPECS:
        raise ValueError("Use the original Round 28 environment")
    current = protocol(ROUND28_CODE)
    if old["code"] not in (ROUND28_CODE, current):
        raise ValueError("Round 28 protocol changed")
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        files = [
            "world/waves.json",
            "world/profiles1.json",
            "world/profiles2.json",
            "C/1/memory.md",
            "C/2/memory.md",
        ]
        freeze(
            base / "manifest.json",
            {
                "sdk": sdk(),
                "agex": version("agex"),
                "models": SPECS,
                "budget": TARGET,
                "reserve_floor": RESERVE,
                "context_bytes": CONTEXT_BYTES,
                "live": live,
                "blocks": blocks,
                "tasks": TASKS,
                "source_code": old["code"],
                "code": {**current, **protocol(["round29"])},
                "inputs": {f: digest((source / f).read_bytes()) for f in files},
            },
        )
        prepare(source, base)
        if prepare_only:
            return
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for block in range(1, blocks + 1):
                order = [
                    (model, arm, task)
                    for model in SPECS
                    for arm in "ABCD"
                    for task in TASKS
                ]
                random.Random(29 + block).shuffle(order)
                jobs = [pool.submit(job, base, block, *args, live) for args in order]
                for pending in jobs:
                    pending.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    run(args.source, args.directory, live=args.live, prepare_only=args.prepare_only)
