"""Repeat only the affected returning session from Round 16 in isolated directories."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path

from . import upstream_trial as trial
from .commons import protocol
from .interfaces import digest, freeze
from .pilot import load, restore_files
from .upstream import ARMS, setup
from .upstream_report import score


def run(source, original, live):
    if trial.digest_json(trial.manifest(source)) != trial.digest_json(
        load(original / "manifest.json")
    ):
        raise ValueError("Changed parent study")
    spent = sum(c["usd"] for c in load(original / "ledger.json"))
    for index in (1, 2):
        base = original / f"repeat-{index}"
        base.mkdir(exist_ok=True)
        cells = [("luna", "package", "haiku", arm) for arm in ARMS]
        with (base / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            freeze(
                base / "manifest.json",
                {
                    "repeat": index,
                    "jobs": cells,
                    "parent": digest((original / "manifest.json").read_bytes()),
                    "code": protocol(["upstream_repeat", "upstream_report"]),
                },
            )
            for job in cells:
                folder = base.joinpath(*job)
                folder.mkdir(parents=True, exist_ok=True)
                expected = load(original.joinpath(*job, "request.json"))
                if trial.request(setup(source, job)) != expected:
                    raise ValueError("Changed request")
                freeze(folder / "request.json", expected)
            if live and not (base / "ledger.json").exists():
                if spent + 0.5 > trial.TARGET:
                    raise ValueError("Insufficient remaining budget")
                with ProcessPoolExecutor(
                    max_workers=3, mp_context=get_context("spawn"), initializer=limit
                ) as pool:
                    list(
                        pool.map(
                            partial(trial.execute, base=base, source=source), cells
                        )
                    )
            ledger = load(base / "ledger.json")
            rows = []
            for job in cells:
                folder = base.joinpath(*job)
                result = load(folder / "result.json")
                calls = [c for c in ledger if c["label"] == "/".join(job)]
                spec = setup(source, job)
                if (
                    not calls
                    or result["requests"] != len(calls)
                    or any(c["reserved"] for c in calls)
                    or result["usd"] != sum(c["usd"] for c in calls)
                    or result["prior"] != [spec["trace"]["run_id"]]
                    or result["trace"] != digest((folder / "trace.json").read_bytes())
                    or result["tree"] != digest((folder / "tree.tar").read_bytes())
                ):
                    raise ValueError("Changed artifacts")
                tree, trace = restore_files(folder)
                grade = score(spec, tree, trace, result["upstream"])
                print(
                    index,
                    job[-1],
                    grade["passed"],
                    grade["binding"],
                    grade["changed"],
                    flush=True,
                )
                rows.append({"arm": job[-1], **result, **grade})
            if sum(row["requests"] for row in rows) != len(ledger):
                raise ValueError("Unmatched ledger entries")
            freeze(base / "summary.json", rows)
            spent += sum(c["usd"] for c in ledger)


def limit():
    trial.TARGET = 0.5


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.source.resolve(), args.original.resolve(), args.live)
