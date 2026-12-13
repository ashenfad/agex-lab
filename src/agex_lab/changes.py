"""Exploratory Round 8 replay with automatically generated change notices."""

import argparse
import fcntl
import json
import random
import shlex
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path

from .benchmark import archive
from .cedar import grade
from .commons import RESERVE_LIMIT, StudyMeter, protocol
from .evolution import manifest, setup
from .interfaces import freeze
from .pilot import load, restore_files
from .runner import MODELS, Live, save, solve

KINDS = ("paths", "commands")


def jobs():
    rows = [
        (m, a, k) for m in MODELS for a in ("open", "shelf", "brief") for k in KINDS
    ]
    random.Random(815).shuffle(rows)
    return rows


def notice(previous, now, kind):
    """Only names of changed or added files in sessions present at both points."""
    refs = []
    for sid in sorted(previous.keys() & now.keys() - {"current"}):
        old = previous[sid][0]
        for path, body in sorted(now[sid][0].items()):
            if old.get(path) != body:
                ref = f"{sid}:{path}"
                refs.append(
                    f"ws-git show {shlex.quote(ref)}" if kind == "commands" else ref
                )
    if not refs:
        return ""
    label = " (read commands)" if kind == "commands" else " (session:path)"
    return "\nChanged files since your last turn" + label + "\n" + "\n".join(refs)


def prepare(source, model, arm, kind):
    old, _ = setup(source, (model, "trip", arm))
    kw, req = setup(source, (model, "latest", arm))
    freeze_request = load(source / model / "latest" / arm / "request.json")
    if (
        req["parents"] != freeze_request["parents"]
        or req["primer"] != freeze_request["primer"]
        or req["prompt"] != freeze_request["prompt"]
    ):
        raise ValueError("Changed parent or instructions")
    note = notice(old["history"], kw["history"], kind)
    kw["primer"] += note
    req["primer"] = kw["primer"] + "\n" + kw["directory"].primer
    req["notice"] = note
    return kw, req


def execute(job, *, source, base):
    model, arm, kind = job
    kw, req = prepare(source, model, arm, kind)
    folder = base / Path(*job)
    folder.mkdir(exist_ok=True, parents=True)
    freeze(folder / "request.json", req)
    if not (folder / "result.json").exists():
        meter = StudyMeter(base, RESERVE_LIMIT, model, "/".join(job))
        provider = Live(meter)
        client = provider.model.provider.client
        timeout = copy(client.timeout)
        timeout.connect = 30
        client.timeout = timeout
        result, trace, tree = solve(provider, **kw)
        save(folder / "trace.json", trace)
        (folder / "tree.tar").write_bytes(archive(tree))
        result.update(usd=sum(c["usd"] for c in meter.calls), requests=len(meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(result["message"])
    tree, _ = restore_files(folder)
    score = grade(tree, "latest")
    freeze(folder / "grade.json", score)
    print(job, result["status"], score, flush=True)


def run(source, base, workers):
    if source == base or source in base.parents or base in source.parents:
        raise ValueError("Use a new output directory")
    plan = {
        "study": "changes",
        "jobs": jobs(),
        "code": protocol(["changes"]),
        "original": manifest(),
    }
    if load(source / "manifest.json") != json.loads(json.dumps(plan["original"])):
        raise ValueError("Changed source study")
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", plan)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            list(pool.map(partial(execute, source=source, base=base), jobs()))
        freeze(base / "manifest.json", {**plan, "original": manifest()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    run(args.source.resolve(), args.output.resolve(), args.workers)
