"""A lab-only view of watched memory using the curator's last reviewed heads."""

import argparse
import json
import os
import random
import shutil
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from functools import partial
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agex.traces import AgexTraces
from nontainer import Ref, Store
from nontainer.conformance.corpus import says
from nontainer.wsgit import register_wsgit
from nontainer.wswatch import Watches

from . import round36, round40, round41
from .commons import protocol
from .curator import HOME, MEMORY
from .ergonomics import sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round27 import CONTEXT_BYTES, say
from .round30_models import Meter
from .round31 import CALLS, READERS
from .round35 import label_for
from .round35_world import BATCHES, peers
from .round36_world import SUBJECT, index_run, ruling
from .runner import save

STUDY = replace(round41.STUDY, number=42, arms=("always", "auto", "trust"))
STATES = ("current", "unrelated", "stale")
ORIGINS = {1: "deepseek", 2: "sol"}
WATCH = f"{HOME}:{MEMORY}"
OTHER = (
    (
        "How should we label the spare key rack?",
        "Group by door, then number each hook.",
    ),
    (
        "Draft the Friday reminder about van parking.",
        "Please keep the loading area clear on Friday.",
    ),
    (
        "Record a supplier bulletin about packaging.",
        "Use the blue sleeves for return labels.",
    ),
    (
        "Suggest a shorter title for our end of year newsletter.",
        "A year at the counter.",
    ),
    (
        "What should go on the staff room notice board?",
        "The duty rota, contact list and upcoming training dates.",
    ),
)


def design():
    rng = random.Random(4201)
    keys = [
        (s, b, m, k)
        for s in STATES
        for b in ORIGINS
        for m in READERS
        for k in BATCHES[b]
    ]
    rng.shuffle(keys)
    order = []
    for key in keys:
        batch = [(*key, a) for a in STUDY.arms]
        rng.shuffle(batch)
        order.extend(batch)
    return order


def annotation(arm, cursors, heads):
    if arm == "always":
        return round40.CHECK
    if arm == "trust":
        return ""
    if arm != "auto":
        raise ValueError(arm)
    lines = []
    for name, head in sorted(heads.items()):
        seen = cursors.get(name, {}).get("head")
        if not head or not seen:
            lines.append(
                f"Review status unavailable for {name}. Verify before relying on it.\n"
            )
        elif head != seen:
            lines.append(
                f"{name} has changed since review. Check for later changes in `ws-git show {name}:.trace/index.md`.\n"
            )
    return "".join(lines)


def heads(store):
    # Fixed visible directory for this study. Never resolve IDs from the document.
    return {sid: store.repo.branches.get(sid) for sid in peers("B")}


@contextmanager
def present(arm, render=annotation):
    # Each reader is isolated in a worker. Decorate the shared lookup before
    # watch comparison, without touching the SDK cache or the underlying file.
    original = Watches._shared

    def lookup(watches, paths):
        current = original(watches, paths)
        if WATCH not in current:
            return current
        if arm not in ("always", "trust"):
            store = watches.ws.store
            with store.resolve(Ref(HOME, store.repo.branches.get(HOME))) as ws:
                cursors = json.loads(ws.files.read("cursors.json"))
            note = render(arm, cursors, heads(store))
        else:
            note = render(arm, {}, {})
        return {**current, WATCH: current[WATCH] + note}

    with patch.object(Watches, "_shared", lookup):
        yield


def effective(state):
    return "stale" if state == "stale" else "current"


def setup(base, previous):
    prior = load(previous / "manifest.json")
    if prior["sdk"] != sdk():
        raise ValueError("Round 41 SDK mismatch")
    sources = {}
    for block, model in ORIGINS.items():
        origin = round41.snapshot(previous, "current", block, model)
        prior_ref = prior["sources"][str(block)]["current"]
        review = load(origin / "result.json")
        if not (review["advanced"] and review["quiet"] and not review["error"]):
            raise ValueError("Missing completed review")
        path = base / f"seed-current{block}"
        shutil.copytree(origin / "store", path)
        with (
            Store(path, traces={"agex": AgexTraces()}) as store,
            store.open(HOME) as ws,
        ):
            raw = ws.files.read(MEMORY).decode()
            cursors = json.loads(ws.files.read("cursors.json"))
            text = raw.removesuffix(round40.CHECK)
            if (
                text == raw
                or round41.source(prior_ref) not in text
                or raw != (origin / "memory.md").read_text()
                or cursors != load(origin / "cursors.json")
                or annotation("auto", cursors, heads(store))
            ):
                raise ValueError("Unverified initial memory")
            ws.files.write(MEMORY, text)
        refs = {}
        for state in STATES:
            seed = base / f"seed-{state}{block}"
            if state != "current":
                shutil.copytree(path, seed)
            with Store(seed, traces={"agex": AgexTraces()}) as store:
                turn = 2 if block == 1 else 4
                if state != "current":
                    with store.open("cedar") as ws:
                        for i, (prompt, reply) in enumerate(OTHER, 1):
                            if state == "stale" and i == turn:
                                prompt = (
                                    SUBJECT
                                    + "\n"
                                    + ruling("stale", block)
                                    + "\nThis replacement bulletin supersedes the previous December 18 bulletin for all counters."
                                )
                                reply = "Recorded the replacement opening convention."
                            say(ws, prompt, says(reply))
                now = heads(store)
                with store.open("reader") as ws:
                    register_wsgit(ws)
                    latest = (
                        index_run(ws, "cedar", 24 + turn)
                        if state == "stale"
                        else prior_ref["latest"]
                    )
                    for ref, rule in [
                        (round41.source(prior_ref), ruling("current", block)),
                        (latest, ruling(effective(state), block)),
                    ]:
                        if rule not in ws.terminal("ws-git show " + ref).stdout:
                            raise ValueError("Unexpected source ruling")
                if bool(annotation("auto", cursors, now)) != (state != "current"):
                    raise ValueError("Unexpected review status")
                refs[state] = {
                    "latest": latest,
                    "pin": round41.source(prior_ref),
                    "head": now["cedar"],
                    "heads": now,
                    "cursors": cursors,
                    "memory": text,
                }
        sources[str(block)] = refs
    return sources


def trial(base, live, group, study=STUDY, render=annotation):
    state, block, model, task, arm = group
    label = label_for(group)
    folder = base / label
    folder.mkdir(parents=True)
    meter = Meter(base, model, label)
    refs = load(base / "manifest.json")["sources"][str(block)][state]
    with TemporaryDirectory(dir=base) as tmp:
        db = shutil.copytree(base / f"seed-{state}{block}", Path(tmp) / "store")
        with Store(db, traces={"agex": AgexTraces()}) as store:
            if heads(store) != refs["heads"]:
                raise ValueError("Source moved")
            result = round36.play(
                store,
                folder,
                meter,
                (effective(state), block, model, task, arm),
                live,
                refs,
                replace(study, presentation=partial(present, render=render)),
                prepared=True,
            )
    save(folder / "result.json", result)
    print(label, result["status"], len(meter.calls), flush=True)
    if meter.stopped:
        raise RuntimeError("Shared spending guard")


def extra_code():
    return protocol(
        [
            "round37",
            "round40",
            "round41",
            "round41_audit",
            "round42_audit",
            "round42",
            "curator",
            "round31",
        ]
    )


def run(
    base,
    previous,
    live=False,
    *,
    study=STUDY,
    schedule=design,
    build=setup,
    render=annotation,
):
    from .round42_audit import grade

    if os.getenv("NONTAINER_KV") or (
        live and not all(os.getenv(k) for k in ("OPENAI_API_KEY", "OPENROUTER_API_KEY"))
    ):
        raise ValueError("Require local stores and both providers for live trials")
    if live and not load(previous / "manifest.json")["live"]:
        raise ValueError("Live runs require the actual reviewed snapshots")
    base.mkdir(parents=True, exist_ok=False)
    order = schedule()
    freeze(
        base / "manifest.json",
        {
            "live": live,
            "sources": build(base, previous),
            "models": READERS,
            "order": order,
            "max_calls": CALLS,
            "budget": TARGET,
            "bytes": CONTEXT_BYTES,
            "agex": version("agex"),
            "sdk": sdk(),
            "code": protocol(round36.modules(study)),
            "extra": extra_code(),
        },
    )
    with ProcessPoolExecutor(max_workers=6, mp_context=get_context("spawn")) as pool:
        for i in range(0, len(order), 12):
            if (
                live
                and i
                and sum(r["usd"] for r in load(base / "ledger.json")) > TARGET - 2
            ):
                raise RuntimeError("Stop before the next matched groups")
            jobs = [
                pool.submit(trial, base, live, g, study, render)
                for g in order[i : i + 12]
            ]
            for job in jobs:
                job.result()
    grade(base, schedule=schedule, render=render)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--feedback", action="store_true")
    args = parser.parse_args()
    if args.feedback:
        if load(args.base / "manifest.json")["extra"] != extra_code():
            raise ValueError("Study changed")
        round36.feedback(args.base, live=args.live, study=STUDY, workers=5)
    elif args.previous:
        run(args.base, args.previous, args.live)
    else:
        parser.error("Supply a Round 41 directory with --previous")
