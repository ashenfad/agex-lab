"""Matched first-use trials of a manually authored peer skill."""

import argparse
import json
import os
import random
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, closing
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agex import Agent
from agex.providers.scripted import ScriptedProvider
from agex.record import dump_run
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.adapters.tools import Toolset
from nontainer.adapters.wssessions import SessionPeer
from nontainer.commons import Commons
from nontainer.conformance.corpus import says
from nontainer.wsgit import register_wsgit

from .commons import protocol
from .curator import HOME, MEMORY, provision
from .ergonomics import EXTRA, sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round27 import CONTEXT_BYTES, command
from .round28_readers import PRIMER
from .round30_models import Meter, Provider
from .round31 import CALLS, READERS
from .round32 import collect
from .round34_variant import scene
from .round34_world import CASES, HINT, OVERVIEW, PROFILES, SKILL, TITLE
from .runner import MODELS, save

ARMS = "ABCD"
MOUNT = f"/commons/{TITLE}/SKILL.md"
AUTHOR = "handbook"
SOURCES = [*PROFILES, HOME]

MODULES = [
    "round34",
    "round34_world",
    "round34_variant",
    "round34_audit",
    "round32",
    "round30_models",
    "round27",
    "round24",
    "runner",
]


def fixture(db, block=1):
    files, _ = scene(block)
    with Store(db, traces={"agex": AgexTraces()}) as store:
        for name in PROFILES:
            with store.open(name) as ws:
                for ref, body in files.items():
                    owner, path = ref.split(":")
                    if name == owner:
                        ws.files.write(path, body)
                ws.commit()
        provision(store)
        with store.open(HOME) as ws:
            ws.files.write(MEMORY, OVERVIEW)
            ws.commit()
        with (
            closing(Commons(store, sessions=SOURCES, viewer="reader")) as view,
            store.open("reader", mounts=view.mounts) as ws,
        ):
            view.register(ws)
            added = ws.terminal(
                "ws-watch add --mode additions /commons/memory/MEMORY.md"
            )
            if not added:
                raise ValueError(added.stderr)


def setup(store, arm):
    if arm == "B":
        with store.open(HOME) as ws:
            ws.files.write(MEMORY, OVERVIEW + "\n" + HINT + "\n")
            ws.commit()
    if arm in "CD":
        with store.open(AUTHOR) as ws:
            ws.files.write(f"shared/{TITLE}/ABOUT.md", "Rental stock procedures.")
            ws.files.write(f"shared/{TITLE}/SKILL.md", SKILL)
            ws.commit()


def scripted(case, arm):
    reads = [f"ws-git show {ref}" for ref in case.refs]
    if arm in "CD":
        reads[:0] = ["ws-commons ls", f"cat {MOUNT}"]
    answer = dict(case.expected, sources=case.refs, math="scripted")
    return ScriptedProvider([command(" && ".join(reads)), says(json.dumps(answer))])


def play(store, folder, meter, task, arm, live, block):
    files, cases = scene(block)
    case = cases[task]
    setup(store, arm)
    owners = SOURCES + ([AUTHOR] if arm in "CD" else [])

    def heads():
        return {name: store.repo.branches.get(name) for name in owners}

    before = heads()
    with ExitStack() as stack:
        commons = stack.enter_context(
            closing(Commons(store, sessions=owners, viewer="reader"))
        )
        primer = PRIMER
        prompt = case.prompt
        if arm in "CD":
            primer += "\n\n" + Commons.skill_hint
            if arm == "D":
                catalog = commons.skill_catalog(authors=[AUTHOR])
                if MOUNT not in catalog:
                    raise ValueError("Missing catalog entry")
                prompt = catalog + "\n\n" + prompt
        ws = stack.enter_context(store.open("reader", mounts=commons.mounts))
        commons.register(ws)
        register_wsgit(ws)
        peers = [
            SessionPeer(sid, title=title, description="")
            for sid, title in PROFILES.items()
        ]
        tools = Toolset(ws, session_directory=lambda: peers, schedules=False)
        stack.enter_context(patch.dict(EXTRA, READERS))
        stack.enter_context(patch.dict(MODELS, READERS))
        provider = Provider(meter) if live else scripted(case, arm)
        agent = Agent(provider, primer=primer, max_steps=CALLS)
        session = stack.enter_context(closing(agent.session(ws, toolset=tools)))
        if session.runs:
            raise RuntimeError("Contaminated initial history")
        save(
            folder / "input.json", {"system": session._system().text, "prompt": prompt}
        )
        start = time.monotonic()
        outcome = session.say(prompt)
        save(folder / "trace.json", dump_run(session.runs[-1]))
        result = {
            "label": meter.label,
            "status": outcome.status,
            "answer": outcome.text,
            "error": outcome.message,
            "seconds": round(time.monotonic() - start, 2),
            "usd": sum(r["usd"] for r in meter.calls),
        }
    if before != heads():
        raise RuntimeError("A source changed")
    # Only resolve fixture literals, never execute a model-provided reference.
    with store.open("verifier") as verifier:
        register_wsgit(verifier)
        for ref in case.refs:
            read = verifier.terminal(f"ws-git show {ref}")
            if not read or read.stdout.strip() != files[ref].strip():
                raise RuntimeError(f"Cannot reopen {ref}")
    return result


def trial(base, live, group, block=1):
    model, task, arm = group
    label = f"read/{model}/{task}/{arm}/1"
    folder = base / label
    folder.mkdir(parents=True, exist_ok=False)
    meter = Meter(base, model, label)
    with TemporaryDirectory(dir=base) as tmp:
        db = Path(tmp) / "store"
        shutil.copytree(base / "seed", db)
        with Store(db, traces={"agex": AgexTraces()}) as store:
            result = play(store, folder, meter, task, arm, live, block)
    save(folder / "result.json", result)
    print(
        label, result["status"], len(meter.calls), round(result["usd"], 5), flush=True
    )
    if meter.stopped:
        raise RuntimeError("Shared spending guard")


def carry(previous, live):
    manifest = load(previous / "manifest.json")
    if (
        manifest["live"] != live
        or manifest.get("skill_surface") != "commons"
        or manifest.get("block", 1) != 1
        or manifest["models"] != READERS
    ):
        raise ValueError("Require the matching first block")
    rows = load(previous / "debrief" / "ledger.json")
    if live and (
        not rows
        or any(row["reserved"] for row in rows)
        or sum(r["label"].startswith("feedback/") for r in rows)
        != len(manifest["order"])
    ):
        raise ValueError("Incomplete first ledger")
    return rows


def run(base, *, live=False, workers=4, previous=None):
    from .round34_audit import grade

    if not hasattr(Commons, "skill_catalog"):
        raise RuntimeError("Round 34 requires Nontainer with Commons.skill_catalog")
    if os.getenv("NONTAINER_KV") or not 1 <= workers <= 4:
        raise ValueError("Local stores only, one to four workers")
    if live and not all(os.getenv(k) for k in ("OPENAI_API_KEY", "OPENROUTER_API_KEY")):
        raise ValueError("Both providers must be configured")
    block = 2 if previous is not None else 1
    prior = carry(previous, live) if previous is not None else []
    base.mkdir(parents=True, exist_ok=False)
    if prior:
        save(base / "ledger.json", prior)
    rng = random.Random(34 if block == 1 else 3402)
    groups = [(model, task) for model in READERS for task in CASES]
    rng.shuffle(groups)
    order = [(m, t, a) for m, t in groups for a in rng.sample(ARMS, 4)]
    freeze(
        base / "manifest.json",
        {
            "live": live,
            "block": block,
            "skill_surface": "commons",
            "carried_calls": len(prior),
            "carried_usd": sum(r["usd"] for r in prior),
            "models": READERS,
            "budget": TARGET,
            "order": order,
            "max_calls": CALLS,
            "bytes": CONTEXT_BYTES,
            "agex": version("agex"),
            "sdk": sdk(),
            "code": protocol(MODULES),
        },
    )
    fixture(base / "seed", block)
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=get_context("spawn")
    ) as pool:
        for i in range(0, len(order), 4):
            if (
                live
                and (i or prior)
                and sum(r["usd"] for r in load(base / "ledger.json")) > TARGET - 2
            ):
                raise RuntimeError("Stop before the next quartet")
            jobs = [pool.submit(trial, base, live, g, block) for g in order[i : i + 4]]
            for job in jobs:
                job.result()
    rows = grade(base)
    if not live and not all(r["strict"] for r in rows):
        raise RuntimeError("Scripted rehearsal failed")


def feedback(base, *, live=False, workers=4):
    import fcntl

    manifest = load(base / "manifest.json")
    if (
        live != manifest["live"]
        or manifest["models"] != READERS
        or manifest["code"] != protocol(MODULES)
    ):
        raise ValueError("Different mode, provider or experiment")
    out = base / "debrief"
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = load(base / "grade.json")
        if len(rows) != len(manifest["order"]):
            raise ValueError("Incomplete grading")
        task = load(base / "ledger.json") if live else []
        if any(r["reserved"] for r in task):
            raise ValueError("Unsettled task calls")
        out.mkdir(exist_ok=False)
        save(out / "ledger.json", task)
        plans = [
            (r["label"].rsplit("/", 1)[0], r["model"]) for r in rows if r["completed"]
        ]
        random.Random(340).shuffle(plans)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            jobs = [
                pool.submit(collect, base, live, name, model, [1])
                for name, model in plans
            ]
            for job in jobs:
                job.result()
        ledger = load(out / "ledger.json")
        if (
            ledger[: len(task)] != task
            or any(r["reserved"] for r in ledger)
            or sum(r["usd"] for r in ledger) > TARGET
        ):
            raise ValueError("Invalid ledger")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--feedback", action="store_true")
    parser.add_argument("--repeat-of", type=Path)
    args = parser.parse_args()
    if args.feedback:
        feedback(args.base, live=args.live)
    else:
        run(args.base, live=args.live, previous=args.repeat_of)
