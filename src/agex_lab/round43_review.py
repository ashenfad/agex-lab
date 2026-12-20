"""Keep the efficacy and revision checks separate in the Round 43 results."""

import sys
from pathlib import Path

from .pilot import load
from .round36_review import paired
from .round39_review import write
from .round41_review import verify_feedback
from .round42_audit import grade
from .round42_review import annotate, summary
from .round43 import ARMS, annotation, design


def comparisons(rows):
    for state, arms in ARMS.items():
        for baseline in arms[:-1]:
            pair = (baseline, "status")
            data = [r for r in rows if r["arm"] in pair and r["state"] == state]
            for metric in (
                "correct",
                "decision",
                "latest",
                "index_row",
                "calls",
                "input_tokens",
                "usd",
            ):
                counts = paired(data, metric, pair)
                yield {
                    "state": state,
                    "baseline": baseline,
                    "variant": "status",
                    "metric": metric,
                    **{k: counts[k] for k in ("lower", "equal", "higher")},
                }


def export(base, path):
    grades = grade(base, schedule=design, render=annotation)
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    feedback = verify_feedback(base, grades, ledger)
    data = list(annotate(base, grades, states=ARMS))
    write(path, list(summary(data, arms_by_state=ARMS)))
    write(path.with_name(path.stem + "-trials.csv"), data)
    write(path.with_name(path.stem + "-pairs.csv"), list(comparisons(data)))
    for name, charges in (
        ("readers", ledger),
        ("feedback", feedback),
        ("total", ledger + feedback),
    ):
        print(name, len(charges), round(sum(r["usd"] for r in charges), 9))


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
