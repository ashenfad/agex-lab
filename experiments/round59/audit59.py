"""Count a defect until the affected owner saves a passing implementation."""

import argparse
from pathlib import Path

import audit58
import desk59 as d
import run59 as run


def flags(grade):
    role = grade["role"]
    legacy = d.LEGACY.get(role)
    features = {k for k, _ in d.REQUESTS[role][: grade["n"]]}
    errors = set(grade["errors"])
    ui = set(grade["view"]["failed"])
    missed = errors | ui
    mutation = grade.get("mutation")
    protected = bool(
        legacy
        and legacy not in errors
        and grade["suite"]["pass"]
        and mutation
        and grade["witness"]
        and not mutation["pass"]
        and "AssertionError" in mutation["log"]
    )
    return {
        "outstanding": {legacy} if legacy and legacy in errors else set(),
        "protected": {legacy} if protected else set(),
        "features": features,
        "missing": features & missed,
        "other": missed - features - {legacy},
        "suite": grade["suite"]["pass"],
        "data": grade["intact"],
    }


def daily(model, arm, day, latest, turns):
    states = [flags(grade) for grade in latest.values()]

    def combine(field):
        return set().union(*(s[field] for s in states))

    rows = [
        t for t in turns if (t["model"], t["arm"]) == (model, arm) and t["day"] <= day
    ]
    remaining = combine("outstanding")
    return {
        "model": model,
        "arm": arm,
        "day": day,
        "outstanding": " ".join(sorted(remaining)),
        "defects": len(remaining),
        "active_defects": len(remaining - {"refunds"}),
        "coverage": " ".join(sorted(combine("protected"))),
        "requested": len(combine("features")),
        "missing": " ".join(sorted(combine("missing"))),
        "regressions": " ".join(sorted(combine("other"))),
        "suite": sum(s["suite"] for s in states),
        "data": all(s["data"] for s in states),
        "calls": sum(t["calls"] for t in rows),
        "usd": round(sum(t["usd"] for t in rows), 8),
        "owner_notes": sum(t["incoming"] for t in rows if t["role"] != "review"),
        "owner_pending": rows[-1]["owner_pending"] if rows else 0,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--partial", action="store_true")
    args = cli.parse_args()
    audit58.audit(args.base, args.partial, runner=run, summarize=daily)
