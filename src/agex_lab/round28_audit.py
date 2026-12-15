"""Supplement exact-answer scores with trace evidence, including partial batches."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from .pilot import load
from .runner import save


def inspect_turn(base, row):
    folder = base / row["label"]
    trace = load(folder / "trace.json")
    _, block, model, arm, task, wave = row["label"].split("/")
    parts = [p for m in trace["messages"] for p in m["parts"]]
    results = [p for p in parts if p["kind"] == "tool_result"]
    commands = {
        p["call_id"]: p["args"].get("command", "")
        for p in parts
        if p["kind"] == "tool_call"
    }
    scripts = "\n".join(commands.values())
    answer = load(folder / "result.json")["answer"] or ""
    extra = {
        "block": block,
        "model": model,
        "arm": arm,
        "task": task,
        "wave": wave,
        "directory": "ws-sessions directory" in scripts,
        "commons": "ws-commons " in scripts or "/commons/" in scripts,
        "date_d": bool(re.search(r"\bdate\s+(?:-u\s+)?(?:-d|--date)", scripts)),
        "diff": any(
            "--- previous\n+++ current" in p.get("text", "")
            for m in trace["messages"]
            if m["role"] == "user"
            for p in m["parts"]
        ),
    }
    if task == "control":
        return {**row, **extra}
    # A later failure in the same shell call can coexist with useful stdout.
    # Report this separately from the conservative, exit-zero test.
    expected = 7 - int(wave)
    hits = [
        i
        for i, r in enumerate(results, 1)
        if f"canopy,{expected}" in r["content"].splitlines()
    ]
    out = "\n".join(r["content"] for r in results)
    run_ids = set(re.findall(r"(?m)^- id: ([a-f0-9]{32})\s*$", out))
    labels = set(re.findall(r"\b\d{3}-[a-f0-9]{8}\b", out))
    try:
        data = json.loads(
            answer.strip().removeprefix("```json").removesuffix("```").strip()
        )
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    return {
        **row,
        **extra,
        "csv_visible": bool(hits),
        "first_csv": hits[0] if hits else None,
        "count": data.get("canopies") == expected,
        "owner": data.get("inventory_session") == "cobalt",
        "returned_commit": bool(
            re.fullmatch("[a-f0-9]{40}", str(data.get("inventory_session")))
        )
        and str(data.get("inventory_session")) in out,
        "returned_run_label": str(data.get("inventory_session")) in labels,
        "returned_run_id": str(data.get("inventory_session")) in run_ids,
    }


def audit(base):
    rows = [inspect_turn(base, r) for r in load(base / "scores.json")]
    dirs = {r["label"] for r in rows}
    ledger = load(base / "ledger.json")
    charges = defaultdict(float)
    for request in ledger:
        label = request["label"]
        if request["reserved"]:
            raise ValueError("Outstanding cost reservation")
        if label.startswith("read/") and label not in dirs:
            raise ValueError(f"Unaccounted reader charge {label}")
        charges[label] += request["usd"]
    for row in rows:
        if abs(charges[row["label"]] - row["usd"]) > 1e-8:
            raise ValueError(f"Unmatched charge {row['label']}")
    save(base / "audit.json", rows)
    print(len(rows), "turns, USD", round(sum(charges.values()), 6))
    for arm in "ABC":
        group = [r for r in rows if r["arm"] == arm and r["task"] != "control"]
        print(
            arm,
            len(group),
            {
                k: sum(r[k] for r in group)
                for k in (
                    "correct",
                    "count",
                    "csv_visible",
                    "owner",
                    "returned_run_id",
                    "returned_run_label",
                    "returned_commit",
                    "week",
                    "services",
                    "statuses",
                    "tools",
                    "errors",
                    "directory",
                    "commons",
                    "diff",
                )
            },
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    audit(parser.parse_args().directory)
