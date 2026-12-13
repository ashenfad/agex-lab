"""Audit the matched Round 5 arms and local SDK runs without calling a provider."""

import argparse
from collections import Counter
from pathlib import Path

from .discovery import revision
from .integration import jobs
from .pilot import load, restore_files
from .scenarios import CASES, grade_native
from .vendor_trial import ARMS, Vendor, grade


def replay(source):
    counts = Counter()
    for stage in ("install", "update"):
        for model, case, _ in jobs(stage):
            for arm in ARMS:
                job = (model, case, arm)
                folder = source / stage / Path(*job)
                before = load(folder / "grade.json")["offline"]
                after = grade(stage, job, restore_files(folder)[0])["offline"]
                counts[before, after] += 1
    return counts


def audit(base, stage, job):
    folder = base / stage / Path(*job)
    result = load(folder / "result.json")
    score = load(folder / "grade.json")
    tree, trace = restore_files(folder)
    case = job[1]
    if stage == "find":
        expected = load(folder / "request.json")["expected"]
        checked = grade_native(CASES[case], expected, True, trace, tree)
    else:
        checked = grade(stage, job, tree)
    if checked != score and load(base / "manifest.json")["study"] in {
        "integration",
        "ergonomics",
    }:
        raise ValueError(f"Grade mismatch in {folder}")
    parts = [p for m in trace["messages"] for p in m["parts"]]
    errors = [p["content"] for p in parts if p["kind"] == "tool_result"]
    commands = [
        p["args"].get("command", "")
        for p in parts
        if p["kind"] == "tool_call" and p["name"] == "terminal"
    ]
    metrics = Counter(
        trials=1,
        passed=score["passed"],
        completed=result["status"] == "completed",
        actions=len(result["tools"]),
        loops=any("control flow is not supported" in s for s in errors),
        path_errors=any("SandboxSys" in s and "path" in s for s in errors),
        search=any("ws-commons search" in s for s in commands),
        usd=result["usd"],
    )
    if stage != "find":
        prefix = f"vendor/{case}/"
        files = {
            k.removeprefix(prefix): v for k, v in tree.items() if k.startswith(prefix)
        }

        metrics.update(
            offline=score["offline"],
            exact=score["exact_code"],
            pinned=score["pinned"],
            clean=score["pinned"]
            and revision(files) == revision(Vendor(stage, "managed").catalog[case][1]),
            ws_lib=any("ws-lib " + stage in s for s in commands),
        )
    return metrics


def report(base):
    print(base)
    for stage in ("find", "install", "update"):
        totals = Counter()
        for job in jobs(stage):
            totals.update(audit(base, stage, job))
        totals["usd"] = round(totals["usd"], 5)
        print(stage, dict(totals))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args()
    print("Offline replay (original, editable)", replay(args.source))
    for base in [args.source, *args.runs]:
        report(base)
