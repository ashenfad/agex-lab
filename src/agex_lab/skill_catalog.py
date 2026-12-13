"""Exploratory Round 12 follow-up. Change only the rendered skill catalog."""

import argparse
import fcntl
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import skill_trial
from .commons import protocol
from .interfaces import freeze
from .pilot import load
from .skill_study import jobs, studio

LABELS = {
    "scheduling": "Reminders in this chat and recurring workspace commands (ws-at, ws-cron). For published apps use building-apps instead.",
    "building-apps": "Build and test web apps and headless jobs that publish with an app (app/api/_cron.py, ws-app-cron). For chat reminders use scheduling instead.",
}


def relabel(text):
    lines = text.split("\n")
    for name, label in LABELS.items():
        prefix = f"- {name}: "
        (index,) = [i for i, line in enumerate(lines) if line.startswith(prefix)]
        lines[index] = prefix + label
    return "\n".join(lines)


def trials():
    return [
        (m, c, "catalog")
        for m, c, a in jobs()
        if a == "current" and c in ("reminder", "app")
    ]


def study(original):
    plan = skill_trial.plan()
    # The base run and this run are kept in separate ledgers.
    if load(original / "manifest.json") != json.loads(json.dumps(plan)):
        raise ValueError("Different protocol")
    return plan | {
        "jobs": trials(),
        "labels": LABELS,
        "code": plan["code"] | protocol(["skill_catalog"]),
    }


def execute(job, *, base):
    from nontainer import skills

    original = skills.catalog
    with patch.object(skills, "catalog", lambda ws: relabel(original(ws))):
        skill_trial.execute(job, base=base)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    base = args.output
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", study(args.baseline))
        doc = load(args.baseline / "current.json")
        with studio() as s:
            if skill_trial.snapshot(s) != doc:
                raise ValueError("Different baseline")
        freeze(base / "catalog.json", doc | {"system": relabel(doc["system"])})
        if args.live:
            with ProcessPoolExecutor(
                max_workers=args.workers, mp_context=get_context("spawn")
            ) as pool:
                list(pool.map(partial(execute, base=base), trials()))


if __name__ == "__main__":
    main()
