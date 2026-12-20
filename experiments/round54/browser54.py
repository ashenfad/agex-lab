"""Cross-check the hidden API probes by submitting the corresponding forms."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from browser53 import check

from agex_lab.pilot import load
from agex_lab.runner import save


def confirm(folder):
    case = folder.parents[1].name
    final = load(folder / "evaluation.json")
    try:
        evidence = check(folder / "world", case)
    except (ValueError, AssertionError) as error:
        print("Inspect", folder, str(error)[-300:], flush=True)
        return False
    assert evidence["snapshot"] == final["snapshot"]
    save(folder / "browser.json", evidence)
    print(folder, evidence["ok"], flush=True)
    return evidence["ok"] == final[case]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    folders = [
        f.parent
        for f in args.base.glob("*/*/*/*/evaluation.json")
        if f.parents[2].name in ("identity", "conflict")
        and not (f.parent / "browser.json").exists()
    ]
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn")) as pool:
        results = list(pool.map(confirm, sorted(folders)))
        assert all(results)
