"""Run a matched local study or audit its saved submissions offline."""

import argparse
import fcntl
import json
import random
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from functools import partial
from importlib import import_module
from multiprocessing import get_context
from pathlib import Path

from .benchmark import archive
from .commons import RESERVE_LIMIT, TARGET, StudyMeter, protocol
from .connected import solve
from .ergonomics import sdk
from .evolution import ACCESS, CONFIG, PRIMER
from .interfaces import digest, freeze
from .pilot import load, restore_files
from .runner import MODELS, Live, save


def plan(study):
    module = import_module("." + study, __package__)
    jobs = [(m, *j) for m in MODELS for j in module.cases()]
    random.Random(91).shuffle(jobs)
    return module, jobs


def manifest(study, jobs):
    return {
        "study": study,
        "models": MODELS,
        "settings": CONFIG,
        "target": TARGET,
        "reserve_limit": RESERVE_LIMIT,
        "sdk": sdk(),
        "jobs": jobs,
        "code": protocol(
            [
                study,
                "comparison",
                "connected",
                "cedar",
                "evolution",
                "commons",
                "runner",
                "benchmark",
                "ergonomics",
                "interfaces",
                "pilot",
                "evolution_report",
                "discovery",
            ]
        ),
    }


def prepare(module, source, job):
    history, tree, prompt, note = module.setup(source, *job)
    from .library_options import library_primer

    primer = "\n".join(filter(None, [PRIMER, ACCESS, note, library_primer()]))
    kw = {
        "prompt": prompt,
        "primer": primer,
        "config": CONFIG,
        "history": history,
        "tree": tree,
    }

    def hashes(files):
        return {k: digest(v) for k, v in files.items()}

    request = {
        "prompt": prompt,
        "primer": primer,
        "inputs": hashes(tree),
        "parents": {
            k: [hashes(t), digest(json.dumps(h, sort_keys=True).encode())]
            for k, (t, h) in history.items()
        },
    }
    return kw, request


def execute(job, *, study, base, source, audit):
    module = import_module("." + study, __package__)
    key = "/".join(job)
    folder = base / key
    kw, request = prepare(module, source, job)
    if not audit:
        folder.mkdir(parents=True, exist_ok=True)
        freeze(folder / "request.json", request)
        if not (folder / "result.json").exists():
            meter = StudyMeter(base, RESERVE_LIMIT, job[0], key)
            provider = Live(meter)
            client = provider.model.provider.client
            timeout = copy(client.timeout)
            timeout.connect = 30
            client.timeout = timeout
            result, trace, tree = solve(provider, **kw)
            save(folder / "trace.json", trace)
            (folder / "tree.tar").write_bytes(archive(tree))
            result.update(
                requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls)
            )
            save(folder / "result.json", result)
    if load(folder / "request.json") != request:
        raise ValueError(f"Inputs changed at {key}")
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{key} stopped: {result['message']}")
    tree, trace = restore_files(folder)
    # A rejected tool call with empty arguments ran no command. Keep it
    # in the original trace and action count, but exclude it from lookups.
    for message in trace["messages"]:
        for part in message["parts"]:
            if part["kind"] == "tool_call" and part["name"] == "terminal":
                part["args"].setdefault("command", "")
    score = module.grade(job, kw["history"], tree, trace)
    if not audit:
        freeze(folder / "grade.json", score)
        print(key, result["status"], score, flush=True)
    if load(folder / "grade.json") != score:
        raise ValueError(f"Grade changed at {key}")
    return dict(
        model=job[0],
        case=job[1],
        arm=job[2],
        **score,
        status=result["status"],
        actions=len(result["tools"]),
        tokens=result["usage"]["output_tokens"],
        requests=result["requests"],
        usd=result["usd"],
    )


def run(study, base, source, workers, audit):
    _module, jobs = plan(study)
    if not audit:
        base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("r" if audit else "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        doc = manifest(study, jobs)
        if not audit:
            freeze(base / "manifest.json", doc)
        saved = load(base / "manifest.json")
        # A recorded grading-only revision can be used for offline replay.
        # Freeze the original manifest for any live invocation.
        if audit and (base / "regrade.json").exists():
            change = load(base / "regrade.json")
            if saved["code"]["comparison"] != change["original"]:
                raise ValueError("Wrong original driver")
            saved["code"]["comparison"] = change["grader"]
        if saved != json.loads(json.dumps(doc)):
            raise ValueError("Source or protocol mismatch")
        worker = partial(execute, study=study, base=base, source=source, audit=audit)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            rows = list(pool.map(worker, jobs))
        if manifest(study, jobs) != doc:
            raise ValueError("Code changed during run")
        ledger = load(base / "ledger.json")
        spent = sum(c["usd"] for c in ledger)
        if (
            any(c["reserved"] for c in ledger)
            or len(ledger) != sum(r["requests"] for r in rows)
            or abs(spent - sum(r["usd"] for r in rows)) > 1e-7
        ):
            raise ValueError("Inconsistent ledger")
        if not audit:
            freeze(base / "results.json", rows)
        if load(base / "results.json") != rows:
            raise ValueError("Results changed")
        print(
            len(rows), "turns", len(ledger), "calls", round(spent, 6), "estimated USD"
        )
        for arm in sorted({r["arm"] for r in rows}):
            group = [r for r in rows if r["arm"] == arm]
            print(
                arm,
                len(group),
                {
                    k: sum(r[k] for r in group)
                    for k, v in group[0].items()
                    if type(v) in (bool, int)
                },
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=("authority", "reuse"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=Path("runs/round8"))
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    run(
        args.study,
        args.output.resolve(),
        args.source.resolve(),
        args.workers,
        args.audit,
    )
