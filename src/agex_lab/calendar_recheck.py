"""Repeat only the signposted calendar tasks after correcting empty intervals."""

import argparse
from pathlib import Path

from . import reuse
from .commons import protocol
from .comparison import run
from .interfaces import digest
from .pilot import load

CORE = "shared/slotkit/core.py"
FIXED = reuse.CAL_CODE.replace(
    "for a, b in blocks))", "for a, b in blocks if a < b))"
).encode()


def cases():
    return [
        (case, arm)
        for case, arm in reuse.cases()
        if case.startswith("calendar-") and arm in ("brief", "prefer")
    ]


def setup(source, model, case, arm):
    frozen = load(source / "manifest.json")
    if frozen["code"]["reuse"] != protocol(["reuse"])["reuse"]:
        raise ValueError("Original library experiment changed")
    original = load(source / model / case / arm / "request.json")
    peers, tree, prompt, note = reuse.setup(None, model, case, arm)
    files = peers["calendar"][0]
    if (
        digest(files[CORE]) != original["parents"]["calendar"][0][CORE]
        or prompt != original["prompt"]
    ):
        raise ValueError("Unmatched calendar fixture")
    files[CORE] = FIXED
    return peers, tree, prompt, note


def grade(job, history, tree, trace):
    score = reuse.grade(job, history, tree, trace)
    copies = [
        p for p, b in tree.items() if p.endswith(".py") and b.strip() == FIXED.strip()
    ]
    score["copy"] = bool(copies)
    score["inline"] = any(
        FIXED.strip() in b and k not in copies
        for k, b in tree.items()
        if k.endswith(".py")
    )
    if copies and score["passed"]:
        score["needed"] |= not reuse.replay(
            {k: b for k, b in tree.items() if k not in copies}, job[1], 1
        )
    return score


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", action="store_true")
    args = parser.parse_args()
    run("calendar_recheck", args.output.resolve(), args.source.resolve(), 4, args.audit)
