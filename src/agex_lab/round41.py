"""Round 41. One scheduled review, then eight independent readers per world."""

import argparse
import json
import os
import shutil
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agex.providers.scripted import ScriptedProvider
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.adapters.tools import Toolset
from nontainer.conformance.corpus import says, writes

from . import round36, round40
from .commons import protocol
from .curator import CHECK, HOME, INSTRUCTIONS, MEMORY, Curator
from .ergonomics import EXTRA, sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round27 import CONTEXT_BYTES, command, observe, tick
from .round30_models import Meter, Provider
from .round31 import CALLS, READERS
from .round35 import label_for
from .round35_world import memory, peers
from .round36_world import STATES, prepare, reminder, ruling
from .runner import MODELS, save

STUDY = replace(
    round40.STUDY, number=41, arms=("before", *READERS), reminder_notes=None
)
RECIPE = (
    INSTRUCTIONS
    + """
Maintain the current supplier feed convention for the rental counters in the
existing overview. Look for later decisions that confirm or replace it.
Keep the directory and live check unchanged. Replace the rule and source
together with the current scoped rule, effective date and one runnable pinned
citation of the governing user record, even for a reaffirmation. Use the form
`ws-git show SESSION@FULL_COMMIT:.trace/runs/RUN_ID/run.md`.
Omit unrelated work. Batch reads and keep the whole file under 1600 characters.
"""
)


def worlds():
    return [(state, block) for state in STATES for block in (1, 2)]


def snapshot(base, state, block, arm):
    return base / arm / f"{state}{block}"


def source(refs):
    return refs["latest"].replace("cedar:", f"cedar@{refs['head']}:")


def plan(store):
    curator = Curator(store, peers("B"))
    with store.open(HOME) as ws:
        tools = Toolset(ws, session_directory=curator.directory, schedules=False)
        result = tools.terminal(CHECK + " --plan")
        if result.is_error:
            raise RuntimeError(result.text)
        return json.loads(result.text)


def setup(base):
    sources = {}
    for block in (1, 2):
        refs = prepare(base, block, STUDY)
        sources[str(block)] = refs
        with Store(base / f"origin-{block}", traces={"agex": AgexTraces()}) as store:
            previous = plan(store)
        if set(previous) != set(peers("B")):
            raise ValueError("Incomplete cursors")
        for state in STATES:
            folder = snapshot(base, state, block, "before")
            folder.mkdir(parents=True)
            shutil.copytree(base / f"seed-{state}{block}", folder / "store")
            text = reminder(block, "cited", refs[state]["pin"]) + round40.CHECK
            (folder / "memory.md").write_text(text)
            with Store(folder / "store", traces={"agex": AgexTraces()}) as store:
                with store.open(HOME) as ws:
                    ws.files.write(MEMORY, text)
                    ws.files.write("instructions.md", RECIPE)
                    ws.files.write("cursors.json", json.dumps(previous))
                pending = plan(store)
                if (
                    set(pending) != {"cedar"}
                    or pending["cedar"]["head"] != refs[state]["head"]
                ):
                    raise ValueError("Unexpected activity since original correction")
                save(folder / "pending.json", pending)
    return sources


def scripted(state, block, refs):
    previous = refs["pin"].split(":")[0]
    current = source(refs).split(":")[0]
    text = (
        memory("B", block, "overview")
        + ruling(state, block)
        + f"\nSource: `ws-git show {source(refs)}`\n"
        + round40.CHECK
    )
    return ScriptedProvider(
        [
            command(
                f"ws-git worktree add --trace --since {previous} review/cedar {current}"
            ),
            command("cat review/cedar/.trace/index.md && ws-git show " + source(refs)),
            writes(MEMORY, text),
            says('["cedar"]'),
        ]
    )


def review(base, live, state, block, model):
    original = snapshot(base, state, block, "before")
    folder = snapshot(base, state, block, model)
    shutil.copytree(original / "store", folder / "store")
    label = f"curate/{model}/{state}{block}"
    meter = Meter(base, model, label)
    refs = load(base / "manifest.json")["sources"][str(block)][state]
    with Store(folder / "store", traces={"agex": AgexTraces()}) as store:
        heads = {sid: store.repo.branches.get(sid) for sid in peers("B")}
        curator = Curator(store, peers("B"), model=READERS[model])
        if not tick(curator):
            raise ValueError("Expected a scheduled review")
        error, reviewed = None, []
        with patch.dict(EXTRA, READERS), patch.dict(MODELS, READERS):
            provider = Provider(meter) if live else scripted(state, block, refs)
            try:
                reviewed = curator.review(lambda _: provider, max_steps=CALLS)
            except Exception as exc:  # noqa: BLE001 - include failed reviews in the sample
                error = f"{type(exc).__name__}: {str(exc)[:300]}"
        observe(store, folder)
        if any(store.repo.branches.get(sid) != head for sid, head in heads.items()):
            raise ValueError("Curator moved a source head")
        cursors = load(folder / "cursors.json")
        advanced = cursors.get("cedar") == load(original / "pending.json")["cedar"]
        # Test the next poll on a copy. Never deliver another turn.
    with TemporaryDirectory(dir=base) as tmp:
        db = shutil.copytree(folder / "store", Path(tmp) / "poll")
        with Store(db, traces={"agex": AgexTraces()}) as store:
            quiet = not tick(Curator(store, peers("B")))
    result = {
        "label": label,
        "reviewed": reviewed,
        "error": error,
        "advanced": advanced,
        "quiet": quiet,
        "calls": len(meter.calls),
        "usd": sum(r["usd"] for r in meter.calls),
    }
    save(folder / "result.json", result)
    print(label, reviewed, advanced, quiet, len(meter.calls), bool(error), flush=True)
    if meter.stopped or (not live and (error or not quiet or not advanced)):
        raise RuntimeError("Review budget or rehearsal failure")


def read(base, live, group):
    state, block, model, _, arm = group
    label = label_for(group)
    folder = base / label
    folder.mkdir(parents=True)
    meter = Meter(base, model, label)
    refs = load(base / "manifest.json")["sources"][str(block)][state]
    origin = snapshot(base, state, block, arm)
    with TemporaryDirectory(dir=base) as tmp:
        db = shutil.copytree(origin / "store", Path(tmp) / "read")
        with Store(db, traces={"agex": AgexTraces()}) as store:
            with store.open(HOME) as ws:
                if ws.files.read(MEMORY) != (origin / "memory.md").read_bytes():
                    raise ValueError("Snapshot changed")
            result = round36.play(
                store, folder, meter, group, live, refs, STUDY, prepared=True
            )
    save(folder / "result.json", result)
    print(label, result["status"], len(meter.calls), flush=True)
    if meter.stopped:
        raise RuntimeError("Budget guard")


def run(base, live=False):
    from .round41_audit import grade

    if os.getenv("NONTAINER_KV") or (
        live and not all(os.getenv(k) for k in ("OPENAI_API_KEY", "OPENROUTER_API_KEY"))
    ):
        raise ValueError("Require local stores and both providers for live trials")
    base.mkdir(parents=True, exist_ok=False)
    order = round36.design(STUDY)
    freeze(
        base / "manifest.json",
        {
            "live": live,
            "sources": setup(base),
            "models": READERS,
            "order": order,
            "max_calls": CALLS,
            "budget": TARGET,
            "bytes": CONTEXT_BYTES,
            "agex": version("agex"),
            "sdk": sdk(),
            "code": protocol(round36.modules(STUDY)),
        },
    )
    with ProcessPoolExecutor(max_workers=6, mp_context=get_context("spawn")) as pool:
        jobs = [
            pool.submit(review, base, live, state, block, model)
            for state, block in worlds()
            for model in READERS
        ]
        for job in jobs:
            job.result()
        for i in range(0, len(order), 6):
            if live and sum(r["usd"] for r in load(base / "ledger.json")) > TARGET - 2:
                raise RuntimeError("Stop before next matched group")
            jobs = [pool.submit(read, base, live, g) for g in order[i : i + 6]]
            for job in jobs:
                job.result()
    grade(base)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--feedback", action="store_true")
    args = parser.parse_args()
    if args.feedback:
        round36.feedback(args.base, live=args.live, study=STUDY)
    else:
        run(args.base, args.live)
