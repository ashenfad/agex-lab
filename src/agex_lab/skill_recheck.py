"""Round 13. Repeat the Round 12 cells with editable runtime and prompt changes."""

import argparse
import fcntl
import json
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import skill_catalog, skill_report, skill_study, skill_trial
from .commons import protocol
from .ergonomics import sdk
from .interfaces import digest, freeze
from .pilot import load

# The lab's fixed replacement stays the same. Its position in Studio moved.
ROUTING = (
    "For a scheduled app route, simulate the due time against testdb on the local "
    "executor and inspect the resulting rows. Preview runs no schedules. "
    "Do both checks if both apply. Headless jobs need no page or browser check."
)


def matched(previous, current):
    """Only Studio source can differ within the versioned Round 12 plan."""
    if previous != json.loads(json.dumps(current | {"studio": previous["studio"]})):
        raise ValueError("Changed tasks, models, versions, limits or lab protocol")


def fingerprint():
    import nontainer_studio
    from nontainer import skills

    guide_roots = [
        Path(skills.__file__).parent / "skills",
        Path(nontainer_studio.__file__).parent.parent / "skills",
    ]
    if not all(p.is_dir() for p in guide_roots):
        raise ValueError("Use the editable Studio checkout")
    return {
        "sdk": sdk(),
        "lab": protocol(["skill_recheck", "skill_catalog", "skill_report"]),
        "skills": [
            digest(
                "".join(
                    f"{p.relative_to(root)} {digest(p.read_bytes())}\n"
                    for p in sorted(root.rglob("*"))
                    if p.is_file() and "__pycache__" not in p.parts
                ).encode()
            )
            for root in guide_roots
        ],
    }


def execute(job, *, base):
    with patch.object(skill_study, "OLD", ROUTING):
        skill_trial.execute(job, base=base)


def read_scores(base, expected):
    rows = [
        json.loads(line) for line in (base / "results.jsonl").read_text().splitlines()
    ]
    keyed = {(r["model"], r["case"], r["arm"]): r for r in rows}
    if len(keyed) != len(rows) or set(keyed) != set(expected):
        raise ValueError(f"Missing, duplicate or unexpected cells under {base}")
    return keyed


def compare(original, base):
    output = []
    for before, after, ids in (
        (original, base, skill_study.jobs() + skill_study.jobs(True)),
        (
            original.with_name(original.name + "-catalog"),
            base / "catalog",
            skill_catalog.trials(),
        ),
    ):
        old, new = read_scores(before, ids), read_scores(after, ids)
        for job in ids:
            output.append({"job": job, "original": old[job], "editable": new[job]})
    (base / "matched.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in output)
    )


def run(original, base, mode, workers):
    if original.resolve() == base.resolve():
        raise ValueError("Use a new output directory")
    previous = load(original / "manifest.json")
    prior_labels = load(
        original.with_name(original.name + "-catalog") / "manifest.json"
    )
    matched(previous, skill_trial.plan())
    matched(
        prior_labels,
        previous
        | {
            "jobs": skill_catalog.trials(),
            "labels": skill_catalog.LABELS,
            "code": previous["code"] | protocol(["skill_catalog"]),
        },
    )
    if mode != "capture":
        read_scores(original, skill_study.jobs() + skill_study.jobs(True))
        read_scores(
            original.with_name(original.name + "-catalog"), skill_catalog.trials()
        )
    base.mkdir(parents=True, exist_ok=True)
    catalog = base / "catalog"
    catalog.mkdir(exist_ok=True)
    with (base / ".lock").open("a") as lock, patch.object(skill_study, "OLD", ROUTING):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "stack.json", fingerprint())
        freeze(base / "manifest.json", skill_trial.plan())
        skill_trial.capture(base)
        freeze(catalog / "manifest.json", skill_catalog.study(base))
        current = load(base / "current.json")
        labels = skill_catalog.relabel(current["system"])
        freeze(catalog / "catalog.json", current | {"system": labels})
        print(
            "Round 12 labels already present:", labels == current["system"], flush=True
        )
        if mode == "live":
            with ProcessPoolExecutor(
                max_workers=workers, mp_context=get_context("spawn")
            ) as pool:
                for group in [skill_study.jobs(), skill_study.jobs(True)]:
                    list(pool.map(partial(execute, base=base), group))
                list(
                    pool.map(
                        partial(skill_catalog.execute, base=catalog),
                        skill_catalog.trials(),
                    )
                )
        if mode == "report":
            skill_report.report(base, spot=True)
            skill_report.report(catalog, baseline=base)
            compare(original, base)
        freeze(base / "manifest.json", skill_trial.plan())
        freeze(base / "stack.json", fingerprint())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("mode", choices=["capture", "live", "report"])
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    run(args.original, args.output, args.mode, args.workers)
