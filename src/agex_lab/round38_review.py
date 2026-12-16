"""Reconcile the reader and debrief ledger and compare the two primer runs."""

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

from nontainer.commons import Commons

from . import round37, round38
from .pilot import load
from .round36_review import export, verify


def memory(trace):
    """Count visible terminal errors and literal commands, once per reader."""
    commands, output = [], []
    for message in trace["messages"]:
        for part in message["parts"]:
            if part["kind"] == "tool_call":
                commands.append(str(part["args"].get("command", "")))
            if part["kind"] == "tool_result":
                output.append(str(part["content"]))
    text = "\n".join(output)
    calls = "\n".join(commands)
    unknown = bool(re.search(r"unknown session(?: or store tag)? 'memory'", text))
    root = "path 'MEMORY.md' does not exist in '.memory'" in text
    return {
        "unknown_memory": unknown,
        "wrong_root": root,
        "address_error": unknown or root,
        "memory_heading": "# Around the workspace" in text,
        "cat_mount": bool(
            re.search(r"""\bcat\s+['"]?/commons/memory/MEMORY\.md\b""", calls)
        ),
        "show_source": bool(
            re.search(
                r"""\bws-git\s+show\s+['"]?\.memory:shared/memory/MEMORY\.md\b""", calls
            )
        ),
        "watch_read": bool(re.search(r"\bws-watch\s+read\b", calls)),
    }


def user_text(trace):
    return [
        p["text"]
        for message in trace["messages"]
        if message["role"] == "user"
        for p in message["parts"]
        if p["kind"] == "text"
    ]


def compare(previous, base):
    """Only compare matched readers with identical source data and watch text."""
    old, new = (load(root / "manifest.json") for root in (previous, base))
    for key in ("live", "sources", "models", "sdk", "agex", "max_calls", "bytes"):
        if old[key] != new[key]:
            raise ValueError(f"Different {key}")
    prior, _, _ = verify(previous, round37.STUDY)
    baseline = {r["label"]: r for r in prior}
    rows, _, _ = verify(base, round38.STUDY)
    metrics = (
        "correct",
        "decision",
        "notice",
        "latest",
        "path_miss",
        "calls",
        "errors",
        "input_tokens",
        "usd",
    )
    for row in rows:
        name = row["label"]
        before, after = [load(root / name / "input.json") for root in (previous, base)]
        if before["system"].count(Commons.skill_hint) != 1:
            raise ValueError("Expected a single historical hint")
        before["system"] = before["system"].replace(Commons.skill_hint, Commons.primer)
        a, b = [load(root / name / "trace.json") for root in (previous, base)]
        if before != after or user_text(a) != user_text(b):
            raise ValueError(f"Unmatched input for {name}")
        pair = {key: row[key] for key in ("model", "state", "block", "task", "arm")}
        for prefix, item, trace, root in (
            ("r37", baseline[name], a, previous),
            ("r38", row, b, base),
        ):
            values = {k: item[k] for k in metrics} | memory(trace)
            # A completed model turn can still return no answer.
            result = load(root / name / "result.json")
            values["has_answer"] = bool((result["answer"] or "").strip())
            pair.update({f"{prefix}_{k}": v for k, v in values.items()})
        yield pair


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()
    export(args.base, args.csv, round38.STUDY)
    if args.compare:
        pairs = list(compare(args.compare, args.base))
        path = args.csv.with_name(args.csv.stem + "-pairs.csv")
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=pairs[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(pairs)
        for model in ("sol", "deepseek"):
            group = [p for p in pairs if p["model"] == model]
            for key in ("address_error", "latest", "decision"):
                print(
                    model,
                    key,
                    Counter((p["r37_" + key], p["r38_" + key]) for p in group),
                )


if __name__ == "__main__":
    main()
