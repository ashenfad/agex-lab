"""Round 43. Positive freshness status and revision-specific change notices."""

import argparse
import random
import shutil
from dataclasses import replace
from pathlib import Path

from . import round36, round42
from .ergonomics import sdk
from .pilot import load
from .round31 import READERS
from .round35_world import BATCHES
from .round36_world import cases

ARMS = {"current": ("trust", "always", "status"), "stale": ("auto", "status")}
STUDY = replace(round42.STUDY, number=43, arms=("always", "trust", "auto", "status"))
CURRENT = "cedar has no new commits since this review.\n"


def annotation(arm, cursors, heads):
    if arm != "status":
        return round42.annotation(arm, cursors, heads)
    # This studied rule has one source. Do not imply the whole overview is current.
    seen = cursors.get("cedar", {}).get("head")
    head = heads.get("cedar")
    if not head or not seen:
        return "Review status unavailable for the supplier rule. Verify before relying on it.\n"
    if head == seen:
        return CURRENT
    return f"cedar has changed since review (now {head}). Check for later changes in `ws-git show cedar:.trace/index.md`.\n"


def design():
    rng = random.Random(4301)
    groups = []
    for block in round42.ORIGINS:
        original = cases("current", block, STUDY)
        corrected = cases("stale", block, STUDY)
        for site in BATCHES[block]:
            for model in READERS:
                for state, arms in ARMS.items():
                    if (
                        state == "stale"
                        and original[site].expected["accept"]
                        == corrected[site].expected["accept"]
                    ):
                        continue
                    group = [(state, block, model, site, arm) for arm in arms]
                    rng.shuffle(group)
                    groups.append(group)
    rng.shuffle(groups)
    return [trial for group in groups for trial in group]


def snapshots(base, previous):
    prior = load(previous / "manifest.json")
    if (
        prior["sdk"] != sdk()
        or prior["models"] != READERS
        or prior["order"] != [list(g) for g in round42.design()]
    ):
        raise ValueError("Expected a matching Round 42 run")
    for block in round42.ORIGINS:
        for state in ARMS:
            refs = prior["sources"][str(block)][state]
            if (refs["head"] == refs["cursors"]["cedar"]["head"]) != (
                state == "current"
            ):
                raise ValueError("Unexpected source head")
            seed = f"seed-{state}{block}"
            shutil.copytree(previous / seed, base / seed)
    return prior["sources"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--feedback", action="store_true")
    args = parser.parse_args()
    if args.feedback:
        if load(args.base / "manifest.json")["extra"] != round42.extra_code():
            raise ValueError("Changed dependencies")
        round36.feedback(args.base, live=args.live, study=STUDY, workers=5)
    elif args.previous:
        round42.run(
            args.base,
            args.previous,
            args.live,
            study=STUDY,
            schedule=design,
            build=snapshots,
            render=annotation,
        )
    else:
        parser.error("Supply a Round 42 run with --previous")
