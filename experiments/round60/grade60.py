"""Follow sealed trials and run the same independent portfolio probes as Round 59."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import run60 as experiment

from agex_lab.pilot import load


def grade(base, workers, follow):
    config = load(base / "protocol.json")
    pending = {experiment.folder(base, row): row[1] for row in config["rows"]}
    pending = {p: r for p, r in pending.items() if not (p / "graded.json").exists()}
    limit = time.monotonic() + 3600
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        jobs = []
        while pending:
            ready = [p for p in pending if (p / "result.json").exists()]
            for p in ready:
                role = pending.pop(p)
                jobs.append(
                    pool.submit(
                        experiment.score59.score,
                        p / "world",
                        load(p / "result.json")["snapshot"],
                        role,
                        experiment.DAYS[role],
                        p / "graded.json",
                    )
                )
            for job in jobs:
                if job.done():
                    job.result()
            if not follow:
                break
            if time.monotonic() > limit:
                raise TimeoutError(list(pending))
            if not ready:
                time.sleep(4)
        for job in jobs:
            job.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    grade(args.base, args.workers, args.follow)
