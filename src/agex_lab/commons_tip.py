"""Post hoc paired handoff check, only where the producer offered a listing."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from multiprocessing import get_context
from pathlib import Path

from .benchmark import archive
from .commons import RESERVE_LIMIT, StudyMeter, grade, jobs, label, protocol
from .commons_view import prepare, snapshot
from .interfaces import freeze
from .pilot import load, restore_files
from .runner import Live, save, solve

TIP = """Inspect shared code before using it. For a module, copy the .py file into
your working directory with cp and import it there. For a command-line script,
run python /commons/<name>/script.py in the terminal. sys.path is unavailable."""


def eligible(base):
    root = base / "review" if (base / "reviewed.json").exists() else base
    for job in jobs("reuse"):
        _, case, arm, producer = job
        if (
            arm == "commons"
            and load(root / "produce" / producer / case / "grade.json")["listings"]
        ):
            yield job


def inputs(base, job):
    kwargs, expected = prepare(base, "reuse", job)
    original = load(base / label("reuse", job) / "request.json")
    if (
        original["primer"] != kwargs["primer"] + "\n" + kwargs["directory"].primer
        or original["prompt"] != kwargs["prompt"]
        or original["settings"] != kwargs["config"]
    ):
        raise ValueError("Unmatched original handoff")
    kwargs["primer"] += "\n" + TIP
    request = {
        **original,
        "primer": kwargs["primer"] + "\n" + kwargs["directory"].primer,
    }
    return kwargs, expected, request


def perform(base, job):
    key = label("tip", job)
    folder = base / key
    folder.mkdir(parents=True, exist_ok=True)
    kwargs, expected, request = inputs(base, job)
    freeze(folder / "request.json", request)
    if not (folder / "result.json").exists():
        meter = StudyMeter(base, RESERVE_LIMIT, job[0], key)
        provider = Live(meter)
        client = provider.model.provider.client
        timeout = copy(client.timeout)
        timeout.connect = 30
        client.timeout = timeout
        result, trace, output = solve(provider, **kwargs)
        save(folder / "trace.json", trace)
        save(folder / "events.json", kwargs["directory"].events)
        (folder / "tree.tar").write_bytes(archive(output))
        result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{key} stopped: {result['message']}")
    tree, trace = restore_files(folder)
    score = grade("reuse", job[1], expected, trace, tree)
    freeze(folder / "grade.json", score)
    print(key, result["status"], score["passed"], flush=True)


def run(base, workers):
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for pins in (
            load(base / "manifest.json")["protocol"],
            load(base / "consumer.json"),
        ):
            if pins != protocol(pins):
                raise ValueError("Changed main experiment")
        if (base / "reviewed.json").exists() and snapshot(base / "review") != load(
            base / "reviewed.json"
        ):
            raise ValueError("Changed listings")
        queue = list(eligible(base))
        freeze(
            base / "tip.json", {"jobs": queue, "protocol": protocol(["commons_tip"])}
        )
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for start in range(0, len(queue), workers):
                batch = [
                    pool.submit(perform, base, j)
                    for j in queue[start : start + workers]
                ]
                for future in batch:
                    future.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    run(args.directory, args.workers)
