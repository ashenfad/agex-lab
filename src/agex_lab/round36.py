"""Frozen 2 x 2 test of reminder citations and a later supplier bulletin."""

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
from .primers import with_commons
from .round24 import TARGET
from .round27 import CONTEXT_BYTES, command
from .round28_readers import PRIMER
from .round30_models import Meter, Provider
from .round31 import CALLS, READERS
from .round32 import collect
from .round35 import label_for
from .round35_world import BATCHES, peers, world
from .round36_world import HINT, ORIGINAL_STUDY, STATES, cases, configure, prepare
from .runner import MODELS, save

MODULES = [
    "round36",
    "round36_world",
    "round36_audit",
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


def modules(study):
    names = [*MODULES, "primers"]
    if study.number == 41:
        names.extend(["round37", "round40", "curator", "round31", "round41_audit"])
    elif study.number == 39:
        names.extend(["round37", "round38", "round38_review"])
    elif study.number in (38, 40):
        names.append("round37")
    if study.number != 36:
        names.append(f"round{study.number}")
    return names


def reader_primer(view, study):
    # Historical replays retain the single skill hint from Round 35B.
    override = Commons.skill_hint if study.number in (36, 37) else None
    return with_commons(PRIMER, view, override=override)


def scripted(case, arm, refs, *, probe=()):
    reads = [f"ws-git show {ref}" for ref in case.refs]
    reads.extend(probe)
    if arm == "cited":
        reads.append("ws-git show " + refs["pin"])
    reads.extend(["ws-git show cedar:.trace/index.md", "ws-git show " + refs["latest"]])
    answer = dict(case.expected, sources=[*case.refs, refs["latest"]], math="scripted")
    return ScriptedProvider([command(" && ".join(reads)), says(json.dumps(answer))])


def play(
    store, folder, meter, group, live, refs, study=ORIGINAL_STUDY, *, prepared=False
):
    state, block, _, task, arm = group
    files, _ = world("B", block)
    case = cases(state, block, study)[task]
    reminder = study.fixed_reminder or arm
    if not prepared:
        configure(
            store,
            block,
            reminder,
            refs["pin"],
            study.reminder_notes[arm] if study.reminder_notes else "",
        )
    owners = [*peers("B"), HOME]

    def heads():
        return {name: store.repo.branches.get(name) for name in owners}

    before = heads()
    with ExitStack() as stack:
        if study.presentation:
            stack.enter_context(study.presentation(arm))
        commons = stack.enter_context(
            closing(Commons(store, sessions=owners, viewer="reader"))
        )
        prompt = case.prompt
        ws = stack.enter_context(store.open("reader", mounts=commons.mounts))
        commons.register(ws)
        register_wsgit(ws)
        directory = [
            SessionPeer(sid, title=title, description="")
            for sid, title in peers("B").items()
        ]
        tools = Toolset(ws, session_directory=lambda: directory, schedules=False)
        stack.enter_context(patch.dict(EXTRA, READERS))
        stack.enter_context(patch.dict(MODELS, READERS))
        terminal = next(t.description for t in tools.tools() if t.name == "terminal")
        if terminal.count(HINT) != 1:
            raise RuntimeError("Missing listing primer")
        provider = (
            Provider(meter)
            if live
            else scripted(case, reminder, refs, probe=study.scripted_reads)
        )
        agent = Agent(provider, primer=reader_primer(commons, study), max_steps=CALLS)
        session = stack.enter_context(closing(agent.session(ws, toolset=tools)))
        if session.runs:
            raise RuntimeError("Contaminated initial history")
        save(
            folder / "input.json",
            {"system": session._system().text, "prompt": prompt, "terminal": terminal},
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


def trial(base, live, group, study=ORIGINAL_STUDY):
    state, block, model, _, _ = group
    label = label_for(group)
    folder = base / label
    folder.mkdir(parents=True, exist_ok=False)
    meter = Meter(base, model, label)
    with TemporaryDirectory(dir=base) as tmp:
        db = Path(tmp) / "store"
        shutil.copytree(base / f"seed-{state}{block}", db)
        with Store(db, traces={"agex": AgexTraces()}) as store:
            refs = load(base / "manifest.json")["sources"][str(block)][state]
            result = play(store, folder, meter, group, live, refs, study)
    save(folder / "result.json", result)
    print(
        label, result["status"], len(meter.calls), round(result["usd"], 5), flush=True
    )
    if meter.stopped:
        raise RuntimeError("Shared spending guard")


def design(study=ORIGINAL_STUDY):
    rng = random.Random(study.number * 100 + 1)
    keys = [
        (block, model, site)
        for block in (1, 2)
        for model in READERS
        for site in BATCHES[block]
    ]
    rng.shuffle(keys)
    order = []
    for block, model, site in keys:
        matched = [
            (state, block, model, site, arm) for state in STATES for arm in study.arms
        ]
        rng.shuffle(matched)
        order.extend(matched)
    return order


def run(base, *, live=False, workers=6, study=ORIGINAL_STUDY, source_builder=None):
    from .round36_audit import grade

    if os.getenv("NONTAINER_KV") or not 1 <= workers <= 6:
        raise ValueError("Local stores only, one to six workers")
    if live and not all(os.getenv(k) for k in ("OPENAI_API_KEY", "OPENROUTER_API_KEY")):
        raise ValueError("Both providers must be configured")
    base.mkdir(parents=True, exist_ok=False)
    order = design(study)
    if source_builder is None:
        sources = {str(block): prepare(base, block, study) for block in (1, 2)}
    else:
        sources = source_builder(base)
    freeze(
        base / "manifest.json",
        {
            "live": live,
            "sources": sources,
            "models": READERS,
            "order": order,
            "max_calls": CALLS,
            "budget": TARGET,
            "bytes": CONTEXT_BYTES,
            "agex": version("agex"),
            "sdk": sdk(),
            "code": protocol(modules(study)),
        },
    )
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=get_context("spawn")
    ) as pool:
        size = len(STATES) * len(study.arms)
        batch = size if size >= workers else 2 * size
        for i in range(0, len(order), batch):
            if (
                live
                and i
                and sum(r["usd"] for r in load(base / "ledger.json")) > TARGET - 2
            ):
                raise RuntimeError("Stop before the next matched sets")
            jobs = [
                pool.submit(trial, base, live, g, study) for g in order[i : i + batch]
            ]
            for job in jobs:
                job.result()
    rows = grade(base, study)
    if not live and not all(r["strict"] and r["supported"] for r in rows):
        raise RuntimeError("Scripted rehearsal failed")


def feedback(base, *, live=False, workers=4, study=ORIGINAL_STUDY):
    import fcntl

    manifest = load(base / "manifest.json")
    if (
        live != manifest["live"]
        or manifest["models"] != READERS
        or manifest["sdk"] != sdk()
        or manifest["code"] != protocol(modules(study))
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
        random.Random(study.number * 10).shuffle(plans)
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


def main(study=ORIGINAL_STUDY, *, copy_sources=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--feedback", action="store_true")
    if copy_sources is not None:
        parser.add_argument("--sources-from", type=Path)
    args = parser.parse_args()
    builder = None
    if getattr(args, "sources_from", None):
        if args.feedback:
            parser.error("Feedback reuses the saved sources")
        from functools import partial

        builder = partial(copy_sources, args.sources_from)
    if args.feedback:
        feedback(args.base, live=args.live, study=study)
    else:
        run(args.base, live=args.live, study=study, source_builder=builder)


if __name__ == "__main__":
    main()
