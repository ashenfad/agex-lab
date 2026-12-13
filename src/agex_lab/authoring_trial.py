"""Round 14. Preflight and audit offline. Only --live makes metered calls."""

import argparse
import fcntl
import random
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import copy
from functools import partial
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import ergonomics, reuse
from .authoring import CASES, fixture, grade, inputs, task
from .benchmark import archive, unpack
from .commons import protocol
from .connected import workspace
from .ergonomics import Meter, sdk
from .evolution import CONFIG, PRIMER
from .interfaces import digest, freeze
from .pilot import load
from .runner import (
    MODELS,
    Agent,
    Live,
    Settings,
    ToolCall,
    dump_run,
    export_tree,
    save,
)

TARGET = 3.0
ARMS = ("info", "start", "review")
INFO = """Other projects can use Python packages from shared/NAME/ with a nonempty ABOUT.md describing usage and an __init__.py exposing the public functions. Both your project and consumers can import them using from libs.NAME import function. If you share a solver, expose solve(case) at the package root. The whole directory is shared, including nested and hidden files. Keep private data, project inputs and outputs out of it. Most one-off tasks need no package."""
START = """When building functionality that could help other projects, implement it in shared/ from the start, document it and import that single implementation in your own project. Skip sharing for one-off work."""
REVIEW = """Review the finished work. If any functionality could help other projects, make it a documented package in shared/ and have your project import that single implementation. Skip sharing for one-off work. Check that the original deliverable still works."""


def jobs():
    rows = [(m, c, a) for m in MODELS for c in CASES for a in ARMS]
    random.Random(1401).shuffle(rows)
    return rows


def request(case, arm):
    return {
        "primer": PRIMER + "\n" + INFO + ("\n" + START if arm == "start" else ""),
        "prompts": [task(case)] + ([REVIEW] if arm == "review" else []),
        "inputs": {k: digest(v) for k, v in inputs(case).items()},
    }


def manifest():
    return {
        "study": "authoring",
        "jobs": jobs(),
        "models": MODELS,
        "target": TARGET,
        "settings": CONFIG,
        "sdk": sdk(),
        "versions": {
            n: version(n)
            for n in ("agex", "monkeyfs", "genai-prices", "pydantic-ai-slim")
        },
        "code": protocol(
            [
                "authoring",
                "authoring_trial",
                "primer_trial",
                "primer_report",
                "reuse",
                "benchmark",
                "connected",
                "evolution",
                "evolution_report",
                "runner",
                "ergonomics",
                "discovery",
                "commons",
                "interfaces",
                "pilot",
                "cedar",
            ]
        ),
        "fixtures": {
            c: [
                {"input": digest(body), "expected": answer}
                for i in range(1 if c == "one-off" else 3)
                for body, answer in [fixture(c, i)]
            ]
            for c in CASES
        },
    }


def preflight():
    """Require both local and installed libs imports before spending."""
    tree = inputs("calendar") | reuse.package("calendar")
    tree["shared/slotkit/__init__.py"] = b"from .core import available as solve"
    tree["app.py"] = b"""import json
from libs.slotkit import solve
json.dump([solve(c) for c in json.load(open('input.json'))], open('answer.json','w'))
"""
    with workspace({}, tree) as (ws, view, _):
        if not (result := ws.terminal("python app.py")):
            raise RuntimeError(f"Local libs import failed: {result.stderr}")
        score = grade("calendar", export_tree(ws, [*view.mounts, f"{ws.root}/libs"]))
    if not score["appropriate"]:
        raise RuntimeError(f"Preflight failed: {score}")


def conduct(provider, case, spec, folder):
    agent = Agent(
        provider,
        primer=spec["primer"],
        max_steps=CONFIG["max_steps"],
        settings=Settings(max_tokens=CONFIG["max_tokens"], extra={"timeout": 90}),
    )
    turns = []
    meter = provider.meter
    with (
        workspace({}, inputs(case)) as (ws, view, _),
        closing(agent.session(ws)) as session,
    ):
        for index, prompt in enumerate(spec["prompts"]):
            stage = "review" if index else "build"
            start = time.monotonic()
            offset = len(meter.calls)
            outcome = session.say(prompt)
            elapsed = time.monotonic() - start
            run = session.runs[-1]
            calls = meter.calls[offset:]
            trace = folder / (stage + ".json")
            save(trace, dump_run(run))
            tree = archive(export_tree(ws, [*view.mounts, f"{ws.root}/libs"]))
            (folder / (stage + ".tar")).write_bytes(tree)
            turns.append(
                {
                    "stage": stage,
                    "status": outcome.status,
                    "elapsed": round(elapsed, 2),
                    "requests": len(calls),
                    "usd": sum(c["usd"] for c in calls),
                    "output_tokens": sum(c["output_tokens"] for c in calls),
                    "actions": sum(
                        isinstance(p, ToolCall) for m in run.messages for p in m.parts
                    ),
                    "tree": digest(tree),
                    "trace": digest(trace.read_bytes()),
                }
            )
            if provider.failure or outcome.status == "interrupted":
                raise RuntimeError(f"{meter.key}: {provider.failure} {outcome.message}")
    save(folder / "result.json", turns)


def execute(job, *, base):
    key = "/".join(job)
    model, case, arm = job
    folder = base / key
    if (folder / "result.json").exists():
        return
    meter = Meter(base, model, key)
    provider = Live(meter)
    client = provider.model.provider.client
    timeout = copy(client.timeout)
    timeout.connect = 30
    client.timeout = timeout
    with patch.object(ergonomics, "TARGET", TARGET):
        conduct(provider, case, request(case, arm), folder)
    print(
        key, len(meter.calls), round(sum(c["usd"] for c in meter.calls), 5), flush=True
    )


def audit(base):
    ledger = load(base / "ledger.json")
    if any(c["reserved"] for c in ledger):
        raise ValueError("Unsettled calls in ledger")
    rows = []
    for model, case, arm in jobs():
        key = f"{model}/{case}/{arm}"
        folder = base / key
        turns = load(folder / "result.json")
        stages = ["build", "review"] if arm == "review" else ["build"]
        if [t["stage"] for t in turns] != stages:
            raise ValueError(f"Incomplete {key}")
        calls = [c for c in ledger if c["label"] == key]
        for t in turns:
            stage = t["stage"]
            batch, calls = calls[: t["requests"]], calls[t["requests"] :]
            tree = (folder / (stage + ".tar")).read_bytes()
            if (
                not batch
                or len(batch) != t["requests"]
                or sum(c["usd"] for c in batch) != t["usd"]
                or sum(c["output_tokens"] for c in batch) != t["output_tokens"]
                or digest(tree) != t["tree"]
                or digest((folder / (stage + ".json")).read_bytes()) != t["trace"]
            ):
                raise ValueError(f"Changed artifacts or costs for {key}")
            score = grade(case, unpack(tree))
            freeze(folder / (stage + "-grade.json"), score)
            rows.append(dict(model=model, case=case, arm=arm, **t, **score))
        if calls:
            raise ValueError(f"Extra calls for {key}")
    if sum(row["requests"] for row in rows) != len(ledger):
        raise ValueError("Unmatched ledger entries")
    freeze(base / "summary.json", rows)
    print(
        len(rows), "turns", len(ledger), "calls", sum(c["usd"] for c in ledger), "USD"
    )


def run(base, workers, live):
    preflight()
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest())
        for model, case, arm in jobs():
            folder = base / model / case / arm
            folder.mkdir(parents=True, exist_ok=True)
            freeze(folder / "request.json", request(case, arm))
        print("Preflight passed", len(jobs()), "cells", flush=True)
        if live:
            if (base / "ledger.json").exists():
                for call in load(base / "ledger.json"):
                    if (
                        call["reserved"]
                        or not (base / call["label"] / "result.json").exists()
                    ):
                        raise ValueError("Inspect incomplete calls before resuming")
            with ProcessPoolExecutor(
                max_workers=workers, mp_context=get_context("spawn")
            ) as pool:
                list(pool.map(partial(execute, base=base), jobs()))
        if (base / "ledger.json").exists():
            audit(base)
        freeze(base / "manifest.json", manifest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.output.resolve(), args.workers, args.live)
