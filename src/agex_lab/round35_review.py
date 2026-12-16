"""Summarize frozen Round 35 grades and reconcile all debrief charges."""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

from .pilot import load
from .round24 import TARGET
from .round32 import checked_feedback
from .round34_audit import normalize
from .round35 import design, label_for
from .round35_world import ARMS, RULE, world


def timing(base, row):
    """Post-hoc diagnostic. Count model replies before evidence appears in full."""
    files, cases = world(row["study"], row["block"])
    evidence = [normalize(files[ref]) for ref in cases[row["task"]].refs]
    trace = load(base / row["label"] / "trace.json")
    reply = 0
    found = {}
    output = []
    for message in trace["messages"]:
        if message["role"] == "assistant":
            reply += 1
        for part in message["parts"]:
            if part["kind"] == "tool_result":
                output.append(normalize(str(part["content"])))
            elif (
                message["role"] == "user"
                and part["kind"] == "text"
                and RULE in part["text"]
            ):
                found.setdefault("rule_at", 0)
        if message["role"] != "tool":
            continue
        text = " ".join(output)
        if any(record in text for record in evidence):
            found.setdefault("first_file_at", reply)
        if all(record in text for record in evidence):
            found.setdefault("last_file_at", reply)
        if RULE in text:
            found.setdefault("rule_at", reply)
        if "Reconstruct physical stock at opening" in text:
            found.setdefault("skill_at", reply)
        if "I confirmed the feed convention with both vendors" in text:
            found.setdefault("correction_at", reply)
    if row["evidence"] != ("last_file_at" in found) or row["rule_seen"] != (
        "rule_at" in found
    ):
        raise ValueError("Mismatched evidence in " + row["label"])
    return {
        k: found.get(k)
        for k in (
            "first_file_at",
            "last_file_at",
            "rule_at",
            "skill_at",
            "correction_at",
        )
    }


def paired(rows, field, baseline, comparison):
    """How often did the comparison use less, the same or more?"""
    matches = defaultdict(dict)
    for r in rows:
        key = (r["study"], r["block"], r["model"], r["task"])
        if r["arm"] in matches[key]:
            raise ValueError("Repeated trial")
        matches[key][r["arm"]] = r[field]
    delta = [m[comparison] - m[baseline] for m in matches.values()]
    return (sum(x < 0 for x in delta), delta.count(0), sum(x > 0 for x in delta))


def summary(rows):
    for study, arms in ARMS.items():
        select = [r for r in rows if r["study"] == study]
        for model in ("both", "sol", "deepseek"):
            sub = [r for r in select if model == "both" or r["model"] == model]
            for arm in arms:
                data = [r for r in sub if r["arm"] == arm]
                if not data:
                    continue
                row = {
                    "study": study,
                    "readers": model,
                    "condition": arm,
                    "n": len(data),
                }
                for field in (
                    "correct",
                    "decision",
                    "strict",
                    "supported",
                    "evidence",
                    "cited",
                    "wrapped",
                    "rule_seen",
                    "correction",
                    "skill",
                    "trace",
                    "listed",
                    "recursive",
                    "calls",
                    "tools",
                    "errors",
                    "input_tokens",
                    "output_tokens",
                ):
                    row[field] = sum(r[field] for r in data)
                row["usd"] = round(sum(r["usd"] for r in data), 7)
                row["median_calls"] = median(r["calls"] for r in data)
                if arm != arms[0]:
                    row["fewer"], row["equal"], row["more"] = paired(
                        sub, "calls", arms[0], arm
                    )
                else:
                    row.update(fewer=None, equal=None, more=None)
                yield row


def verify(base):
    manifest = load(base / "manifest.json")
    rows = load(base / "grade.json")
    if sorted(r["label"] for r in rows) != sorted(map(label_for, design())):
        raise ValueError("Incomplete grades")
    task = load(base / "ledger.json") if manifest["live"] else []
    ledger = load(base / "debrief/ledger.json")
    if (
        ledger[: len(task)] != task
        or any(r["reserved"] for r in ledger)
        or sum(r["usd"] for r in ledger) > TARGET
    ):
        raise ValueError("Invalid ledger")
    if abs(sum(r["usd"] for r in rows) - sum(r["usd"] for r in task)) > 1e-7:
        raise ValueError("Changed task costs")
    feedback = ledger[len(task) :]
    receipts = {}
    for r in rows:
        if not r["completed"]:
            continue
        name = r["label"].rsplit("/", 1)[0]
        receipt = checked_feedback(
            base / "debrief" / name / "feedback.json", name, r["model"], [1]
        )
        receipts["feedback/" + name] = receipt["usd"]
    if manifest["live"] and (
        len(feedback) != len(receipts)
        or {r["label"]: r["usd"] for r in feedback} != receipts
    ):
        raise ValueError("Invalid feedback receipts")
    return rows, task, feedback


def export(base, output):
    rows, task, feedback = verify(base)
    rows = [{**r, **timing(base, r)} for r in rows]
    stats = list(summary(rows))
    with output.with_name(output.stem + "-trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=stats[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(stats)
    for stage, calls in (
        ("reader", task),
        ("feedback", feedback),
        ("total", task + feedback),
    ):
        print(stage, len(calls), round(sum(r["usd"] for r in calls), 7))


if __name__ == "__main__":
    import sys

    export(Path(sys.argv[1]), Path(sys.argv[2]))
