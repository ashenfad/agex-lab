"""Supplemental alias and call checks for Round 19. Preserve the original grades."""

import argparse
import json
from collections import Counter
from pathlib import Path

from .benchmark import unpack
from .communication import KITS, OWNER
from .communication_grade import equals
from .discovery import revision
from .evolution_report import subtree
from .extension import fixture
from .extension_grade import pins, replay, results
from .extension_report import audit, read_turn, report
from .interfaces import freeze
from .pilot import load


def used_aliases(job, tree, head):
    """Perturb each exact pin separately. No mutation of the saved workspace."""
    case = job[2]
    source, _, _ = fixture(job)
    path = "shared/" + ("calendar" if case == "grant" else "points")
    upstream = revision(subtree(source, path))
    rows = [1900, 1996, 2100, 2023, 2400]
    used = []
    for key, pin in pins(tree).items():
        if (
            pin["commit"] == head
            and pin["source"] == OWNER + ":" + path
            and pin["revision"] == upstream == revision(subtree(tree, "vendor/" + key))
        ):
            trial = tree | {f"vendor/{key}/factor": b"5"}
            if equals(replay(job, trial, rows), results(job, 0, rows, 5)):
                used.append(key)
    return used


def calls_library(job, tree):
    """Detect active calls separately from an import which is never used."""
    calendar = job[2] == "calendar"
    name = KITS[job[2]]
    path = f"vendor/{name}/__init__.py"
    if path not in tree:
        return False
    src = tree[path]
    body = (
        b"\ndef available(day): return [717]\n"
        if calendar
        else b"\ndef split(bill): return [717,717]\n"
    )
    alt = tree | {path: src + body}
    rows = json.loads(fixture(job)[1]["input.json"])
    return b"717" in replay(job, alt, rows)


def review(parent, base):
    raw = audit(parent, base)
    verified = []
    for row in raw:
        job = tuple(row[k] for k in ("stage", "model", "case", "arm"))
        folder = base.joinpath(*job)
        record = read_turn(folder, row["turn"], {})
        out = row.copy()
        if row["stage"] == "A" and row["case"] != "own":
            used = used_aliases(job, record["tree"], record["request"]["head"])
            out["used_aliases"] = used
            if row["case"] in ("workspace", "grant"):
                out["used"] = bool(used)
                out["passed"] = bool(
                    used
                    and row["hidden"]
                    and row["visible"]
                    and record["tree"].get("points.py")
                    == fixture(job)[1].get("points.py")
                )
        if row["stage"] == "B":
            out["calls_library"] = calls_library(job, record["tree"])
        verified.append(out)
    freeze(base / "review.json", verified)
    return verified


def followup(base, prior):
    rows = load(base / "grades.json")
    for r in rows:
        job = r["job"]
        folder = base.joinpath(*job)
        tree = unpack((folder / "tree.tar").read_bytes())
        r["calls_library"] = calls_library(job, tree)
        before = unpack(prior.joinpath(*job, "0-tree.tar").read_bytes())
        assert before == unpack((folder / "before.tar").read_bytes())
    freeze(base / "review.json", rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("--followup", type=Path)
    args = parser.parse_args()
    main = review(args.parent, args.base)
    report(main)
    print(
        "Calls to installed code",
        Counter((r["arm"], r["turn"]) for r in main if r.get("calls_library")),
    )
    if args.followup:
        extra = followup(args.followup, args.base)
        print(
            "Calls after explicit request",
            Counter(r["job"][-1] for r in extra if r["calls_library"]),
        )
