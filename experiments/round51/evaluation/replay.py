"""Replay sealed owner projects on copied stores. Run with PYTHONPATH=experiments/round51."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path

from grade import assess, role_for

from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.snapshots import verify


def replay(folder):
    key = load(folder / "result.json")["snapshot"]
    verify(folder / "world", key)
    file = folder / "evaluation.json"
    if file.exists():
        if load(file)["snapshot"] != key:
            raise ValueError("Stale grade")
        return
    results = assess(folder, role_for(folder.parent.name))
    verify(folder / "world", key)
    save(file, {"snapshot": key, **results})
    print(
        folder,
        results["original_page"]["ok"],
        results["unseen_page"]["ok"],
        results["posts"],
        flush=True,
    )


def run(base, watch):
    names = [base.joinpath(*key) for key in load(base / "manifest.json")["order"]]
    with ProcessPoolExecutor(max_workers=2, mp_context=get_context("spawn")) as pool:
        while names:
            available = [f for f in names if (f / "result.json").is_file()]
            pending = {pool.submit(replay, f): f for f in available}
            for task in as_completed(pending):
                task.result()
                names.remove(pending[task])
            if not watch or (base / "end").exists():
                break
            if not available:
                time.sleep(6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    run(args.base, args.watch)
