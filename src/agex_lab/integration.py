"""Replay the Round 5 command and managed conditions against editable nontainer."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path

import nontainer
from nontainer import Store

from .benchmark import ROOT, archive
from .commons import RESERVE_LIMIT, TARGET, StudyMeter, protocol
from .discovery import inputs, request, trials
from .interfaces import digest, freeze
from .library_options import library_options
from .pilot import load, restore_files
from .runner import MODELS, Live, restore, save, solve
from .scenarios import CASES, grade_native
from .vendor_trial import PACKAGES, collection, grade, setup


def jobs(stage):
    if stage == "find":
        return [j for j in trials() if j[-1] == "command"]
    return [(model, name, "managed") for name in PACKAGES for model in MODELS]


def prepare(base, stage, job):
    from nontainer.commons import Commons

    if stage == "find":
        kw, expected = inputs(None, job)
        sources = kw["history"]
    else:
        kw, expected = setup(base, stage, job)
        sources = {
            origin["session"]: (
                {origin["path"] + "/" + path: body for path, body in files.items()},
                None,
            )
            for _, origin, files in collection(stage)
        }
    # Keep the frozen runner and its ws-git history intact. The capture is
    # detached, so the source store can be closed before opening the consumer.
    with closing(Store(memory=True)) as store:
        restore(store, sources)
        view = Commons(
            store, sessions=sources, viewer="current", root=ROOT, **library_options()
        )
    kw.update(directory=view, mounts=view.mounts)
    return kw, expected


def execute(job, *, source, base, stage):
    key = "/".join((stage, *job))
    folder = base / key
    folder.mkdir(parents=True, exist_ok=True)
    kw, expected = prepare(base, stage, job)
    original = load(source / key / "request.json")
    actual = request(kw, expected)
    if actual != {**original, "primer": actual["primer"]}:
        raise ValueError(f"Changed Round 5 task {key}")
    freeze(folder / "request.json", actual)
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
        result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{key} stopped: {result['message']}")
    tree, trace = restore_files(folder)
    if stage == "find":
        score = grade_native(CASES[job[1]], expected, True, trace, tree)
    else:
        score = grade(stage, job, tree)
    freeze(folder / "grade.json", score)
    print(key, result["status"], score["passed"], flush=True)


def run(source, base, workers):
    if source == base or source in base.parents or base in source.parents:
        raise ValueError("Use a separate output directory")
    if load(source / "manifest.json")["study"] != "discovery":
        raise ValueError("Expected Round 5 inputs")
    sdk = Path(nontainer.__file__).parent
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "study": "integration",
                "target": TARGET,
                "reservation_limit": RESERVE_LIMIT,
                "models": MODELS,
                "code": protocol(
                    [
                        "integration",
                        "runner",
                        "discovery",
                        "vendor_trial",
                        "commons_view",
                        "scenarios",
                    ]
                ),
                "sdk": {
                    k: digest((sdk / (k + ".py")).read_bytes())
                    for k in ("runtime", "commons", "wslib")
                },
            },
        )
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for stage in ("install", "update", "find"):
                if stage == "update":
                    freeze(
                        base / "parents.json",
                        {
                            "/".join(job): [
                                digest((base / "install" / Path(*job) / f).read_bytes())
                                for f in ("tree.tar", "trace.json")
                            ]
                            for job in jobs(stage)
                        },
                    )
                task = partial(execute, source=source, base=base, stage=stage)
                list(pool.map(task, jobs(stage)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    run(args.source.resolve(), args.output.resolve(), args.workers)
