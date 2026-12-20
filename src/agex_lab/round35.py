"""Matched discovery and procedure trials under one locked spending limit."""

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
from .curator import HOME
from .ergonomics import EXTRA, sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round27 import CONTEXT_BYTES, command
from .round30_models import Meter, Provider
from .round31 import CALLS, READERS
from .round32 import collect
from .round35_world import ARMS, SKILL_PATH, configure, peers, primer, seed, world
from .runner import MODELS, save

MODULES = [
    "round35",
    "round35_world",
    "round35_audit",
    "round34_world",
    "round34_variant",
    "round34_review",
    "round28_readers",
    "round32",
    "round30_models",
    "round27",
    "round24",
    "runner",
]


def scripted(ws, case, arm):
    reads = [f"ws-git show {ref}" for ref in case.refs]
    if arm == "skill":
        reads[:0] = ["ws-commons ls", f"cat {SKILL_PATH}"]
    if arm == "overview":
        index = ws.terminal("ws-git show cedar:.trace/index.md")
        run = next(
            line.split()[0]
            for line in index.stdout.splitlines()
            if line.startswith("002-")
        )
        reads.append(f"ws-git show cedar:.trace/runs/{run}/run.md")
    answer = dict(case.expected, sources=case.refs, math="scripted")
    return ScriptedProvider([command(" && ".join(reads)), says(json.dumps(answer))])


def play(store, folder, meter, group, live):
    study, block, _, task, arm = group
    files, cases = world(study, block)
    case = cases[task]
    configure(store, study, block, arm)
    owners = [*peers(study), HOME]

    def heads():
        return {name: store.repo.branches.get(name) for name in owners}

    before = heads()
    with ExitStack() as stack:
        commons = stack.enter_context(
            closing(Commons(store, sessions=owners, viewer="reader"))
        )
        prompt = case.prompt
        ws = stack.enter_context(store.open("reader", mounts=commons.mounts))
        commons.register(ws)
        register_wsgit(ws)
        directory = [
            SessionPeer(sid, title=title, description="")
            for sid, title in peers(study).items()
        ]
        tools = Toolset(ws, session_directory=lambda: directory, schedules=False)
        stack.enter_context(patch.dict(EXTRA, READERS))
        stack.enter_context(patch.dict(MODELS, READERS))
        provider = Provider(meter) if live else scripted(ws, case, arm)
        agent = Agent(provider, primer=primer(study, arm), max_steps=CALLS)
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


def label_for(group):
    study, block, model, task, arm = group
    return f"read/{study}/{block}/{model}/{task}/{arm}/1"


def trial(base, live, group):
    study, block, model, _, _ = group
    label = label_for(group)
    folder = base / label
    folder.mkdir(parents=True, exist_ok=False)
    meter = Meter(base, model, label)
    with TemporaryDirectory(dir=base) as tmp:
        db = Path(tmp) / "store"
        shutil.copytree(base / f"seed-{study}{block}", db)
        with Store(db, traces={"agex": AgexTraces()}) as store:
            result = play(store, folder, meter, group, live)
    save(folder / "result.json", result)
    print(
        label, result["status"], len(meter.calls), round(result["usd"], 5), flush=True
    )
    if meter.stopped:
        raise RuntimeError("Shared spending guard")


def design():
    rng = random.Random(3501)
    order = []
    for study, arms in ARMS.items():
        triples = [
            (block, model, task)
            for block in (1, 2)
            for model in READERS
            for task in world(study, block)[1]
        ]
        rng.shuffle(triples)
        for block, model, task in triples:
            order.extend(
                (study, block, model, task, arm) for arm in rng.sample(arms, 3)
            )
    return order


def run(base, *, live=False, workers=6):
    from .round35_audit import grade

    if not hasattr(Commons, "skill_hint"):
        raise RuntimeError("Requires the Commons skill primer")
    if os.getenv("NONTAINER_KV") or not 1 <= workers <= 6:
        raise ValueError("Local stores only, one to six workers")
    if live and not all(os.getenv(k) for k in ("OPENAI_API_KEY", "OPENROUTER_API_KEY")):
        raise ValueError("Both providers must be configured")
    base.mkdir(parents=True, exist_ok=False)
    order = design()
    freeze(
        base / "manifest.json",
        {
            "live": live,
            "models": READERS,
            "order": order,
            "max_calls": CALLS,
            "budget": TARGET,
            "bytes": CONTEXT_BYTES,
            "agex": version("agex"),
            "sdk": sdk(),
            "code": protocol(MODULES),
        },
    )
    for study in ARMS:
        for block in (1, 2):
            seed(base / f"seed-{study}{block}", study, block)
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=get_context("spawn")
    ) as pool:
        for i in range(0, len(order), 6):
            if (
                live
                and i
                and sum(r["usd"] for r in load(base / "ledger.json")) > TARGET - 2
            ):
                raise RuntimeError("Stop before the next matched sets")
            jobs = [pool.submit(trial, base, live, g) for g in order[i : i + 6]]
            for job in jobs:
                job.result()
    rows = grade(base)
    if not live and not all(r["strict"] and r["supported"] for r in rows):
        raise RuntimeError("Scripted rehearsal failed")


def feedback(base, *, live=False, workers=4):
    import fcntl

    manifest = load(base / "manifest.json")
    if (
        live != manifest["live"]
        or manifest["models"] != READERS
        or manifest["sdk"] != sdk()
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
        random.Random(350).shuffle(plans)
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
    args = parser.parse_args()
    if args.feedback:
        feedback(args.base, live=args.live)
    else:
        run(args.base, live=args.live)
