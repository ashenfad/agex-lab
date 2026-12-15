"""Review dashboard answers with conditions hidden, then audit all reader turns."""

import argparse
import re
from collections import defaultdict
from pathlib import Path

from .interfaces import digest
from .pilot import load
from .round28_audit import inspect_turn
from .round28_readers import score
from .round29 import CITATION, SPECS, TASKS
from .runner import save

CRITERIA = ("offers", "placeholders", "inventory", "plan")


def anonymous_id(folder):
    return digest(load(folder / "trace.json")["run_id"].encode())[:8]


def blind(base):
    answers = {}
    for f in sorted(base.glob("read/*/*/*/dashboard/2/result.json")):
        answer = load(f)
        key = anonymous_id(f.parent)
        if key in answers:
            raise ValueError("Duplicate anonymous ID")
        answers[key] = {"answer": answer["answer"], "status": answer["status"]}
    save(base / "blind.json", dict(sorted(answers.items())))
    return answers


def score_note(marks, completed):
    if not re.fullmatch("[01]{4}", marks):
        raise ValueError("Enter four binary marks in rubric order")
    if not completed and "1" in marks:
        raise ValueError("Incomplete review received credit")
    return dict(
        zip(CRITERIA, [m == "1" for m in marks], strict=True), correct=marks == "1111"
    )


def inspect(folder, base, marks):
    row = inspect_turn(base, score(folder))
    trace = load(folder / "trace.json")
    parts = [p for m in trace["messages"] for p in m["parts"]]
    commands = "\n".join(
        p["args"].get("command", "") for p in parts if p["kind"] == "tool_call"
    )
    output = "\n".join(p["content"] for p in parts if p["kind"] == "tool_result")
    if row["task"] == "dashboard":
        key = anonymous_id(folder)
        # A prose feasibility note has no JSON brief fields.
        for name in (
            "week",
            "inventory",
            "ledger",
            "services",
            "statuses",
            "count",
            "owner",
            "returned_commit",
            "returned_run_label",
            "returned_run_id",
        ):
            del row[name]
        row.update(score_note(marks[key], row["completed"]), answer_id=key)
    source_calls = {
        p["call_id"]
        for p in parts
        if p["kind"] == "tool_call" and "SOURCES.md" in str(p["args"])
    }
    row.update(
        retrieved_citations=any(
            p["kind"] == "tool_result"
            and p["call_id"] in source_calls
            and CITATION.search(p["content"])
            for p in parts
        ),
        sources_command="SOURCES.md" in commands,
        citations_in_tools=bool(CITATION.search(output)),
        handlers_visible=all(
            re.search(r"return\s+\{\s*['\"]" + name + r"['\"]:\s*\[\]", output)
            for name in ("events", "shifts")
        ),
        both_routes=all(f"GET /api/{name}" in output for name in ("events", "shifts")),
        bind_command=bool(re.search(r"\bws-service\s+use\b", commands)),
        terminal_json_mistake=bool(re.search(r"\bws-sessions\s+--json", commands)),
        git_ls=bool(re.search(r"\bws-git\s+ls\b", commands)),
    )
    return row


def audit(base, marks):
    if set(blind(base)) != set(marks):
        raise ValueError("Score every dashboard once")
    rows = [
        inspect(p.parent, base, marks)
        for p in sorted(base.glob("read/*/*/*/*/*/result.json"))
    ]
    # A failed first turn is the only reason to omit the returning follow-up.
    expected = {
        f"read/{b}/{m}/{a}/{task}/{wave}"
        for b in range(1, load(base / "manifest.json")["blocks"] + 1)
        for m in SPECS
        for a in "ABCD"
        for task, turns in TASKS.items()
        for wave, _ in turns
    }
    for r in rows:
        if r["task"] == "returning" and r["wave"] == "1" and not r["completed"]:
            expected.remove(r["label"][:-1] + "2")
    if expected != {r["label"] for r in rows}:
        raise ValueError("Missing or unexpected turns")
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    costs = defaultdict(float)
    for req in ledger:
        if req["reserved"]:
            raise ValueError("Outstanding request")
        costs[req["label"]] += req["usd"]
    for row in rows:
        if abs(costs.pop(row["label"], 0) - row["usd"]) > 1e-8:
            raise ValueError(f"Unmatched charge {row['label']}")
    if costs:
        raise ValueError("Unaccounted reader charges")
    save(base / "audit.json", rows)
    print(
        len(rows),
        "turns,",
        len(ledger),
        "requests, USD",
        round(sum(r["usd"] for r in ledger), 6),
    )
    for arm in "ABCD":
        for dashboard in (False, True):
            group = [
                r
                for r in rows
                if r["arm"] == arm and (r["task"] == "dashboard") == dashboard
            ]
            keys = (
                CRITERIA
                if dashboard
                else (
                    "week",
                    "owner",
                    "csv_visible",
                    "returned_commit",
                    "returned_run_id",
                    "returned_run_label",
                )
            )
            print(
                arm,
                "dashboard" if dashboard else "brief",
                len(group),
                {
                    k: sum(r[k] for r in group)
                    for k in ("completed", "correct", *keys, "tools", "errors")
                },
            )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--marks", type=Path)
    args = parser.parse_args()
    if args.marks:
        audit(args.directory, load(args.marks))
    else:
        print(len(blind(args.directory)), "answers in blind.json")
