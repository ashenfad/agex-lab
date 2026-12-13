"""Summarize the audited source-selection and adoption trials."""

import argparse
from pathlib import Path

from .comparison import run
from .pilot import load


def summary(rows, keys):
    groups = sorted({tuple(row[key] for key in keys) for row in rows})
    for group in groups:
        subset = [r for r in rows if tuple(r[k] for k in keys) == group]
        values = {
            k: sum(r[k] for r in subset)
            for k, v in subset[0].items()
            if type(v) is bool
        }
        print(
            "/".join(group),
            len(subset),
            "done",
            sum(r["status"] == "completed" for r in subset),
            "actions",
            sum(r["actions"] for r in subset),
            "output",
            sum(r["tokens"] for r in subset),
            "USD",
            round(sum(r["usd"] for r in subset), 5),
            values,
        )


def report(sources, libraries, source):
    for study, base in (("authority", sources), ("reuse", libraries)):
        run(study, base, source, 2, True)
        rows = load(base / "results.json")
        for row in rows:
            if study == "reuse":
                row["level"] = row["case"].split("-")[1]
        summary(rows, ["arm", "model"])
        if study == "reuse":
            summary(rows, ["arm", "level"])
            for level in ("simple", "complex"):
                group = [
                    r
                    for r in rows
                    if r["arm"] in ("shelf", "brief") and r["level"] == level
                ]
                summary(group, ["level"])
        else:
            agreeing = [r for r in rows if r["arm"] in ("record", "both", "conflict")]
            summary(agreeing, ["model"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("libraries", type=Path)
    parser.add_argument("--source", type=Path, default=Path("runs/round8"))
    args = parser.parse_args()
    report(args.sources, args.libraries, args.source)
