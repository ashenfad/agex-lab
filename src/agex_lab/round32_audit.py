"""Review debrief text without labels, then join observations to graded traces."""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

from .interfaces import digest, freeze
from .pilot import load

# Explicit complaints about browsing a project's files or requests for such
# a feature. Generic discovery, multi-file cat, and praise alone do not count.
FIELDS = ("listing", "clipping", "top_listing")
COLUMNS = (
    "id",
    "name",
    "model",
    "waves",
    "calls",
    "tool_calls",
    "tool_errors",
    "tried_listing",
    "watch_clipped",
    "mentioned_memory_path",
    *FIELDS,
)


def anonymous(base):
    rows = load(base / "debrief/reports.json")
    result = {}
    for row in rows:
        key = digest(row["name"].encode())[:8]
        if key in result or row["error"] or not row["answer"]:
            raise ValueError("Check feedback IDs and errors")
        result[key] = row
    freeze(
        base / "debrief/blind.json", {k: r["answer"] for k, r in sorted(result.items())}
    )
    return result


def history_records(base):
    """Pair each returning branch with its single shared Round 33 opening."""
    turns = defaultdict(list)
    for file in ("effort.json", "notes.json"):
        for row in load(base / file):
            name, _ = row["label"].rsplit("/", 1)
            turns[name].append(row)
    for name, group in sorted(turns.items()):
        kind = group[0].get("kind")
        if kind == "initial":
            continue
        if kind in {"diff", "snapshot", "additions"}:
            initial = name.rsplit("-", 1)[0] + "-initial/returning"
            group = [*turns.get(initial, ()), *group]
        yield name, group


def compare(base, codes):
    responses = anonymous(base)
    if set(codes) != set(responses):
        raise ValueError("Score each debrief exactly once")
    turns = dict(history_records(base))
    rows = []
    for key, entry in sorted(responses.items()):
        bits = codes[key]
        if not re.fullmatch("[01]{3}", bits) or bits[2] == "1" and bits[0] == "0":
            raise ValueError(f"Invalid code for {key}")
        name = entry["name"]
        records = turns[name]
        if sorted(int(r["label"].split("/")[-1]) for r in records) != entry["waves"]:
            raise ValueError("Unmatched history")
        paths = [
            base / r["label"].removeprefix("curate/") / "trace.json" for r in records
        ]
        opened = any(
            "MEMORY.md" in str(p["args"])
            for f in paths
            for m in load(f)["messages"]
            for p in m["parts"]
            if p["kind"] == "tool_call"
        )
        rows.append(
            {
                "id": key,
                "name": name,
                "model": entry["model"],
                "waves": len(records),
                **{
                    field: sum(r[field] for r in records)
                    for field in ("calls", "tool_calls", "tool_errors")
                },
                "tried_listing": any(r["guessed_listing"] for r in records),
                "watch_clipped": any(r.get("truncated", False) for r in records),
                "mentioned_memory_path": opened,
                **dict(zip(FIELDS, [x == "1" for x in bits], strict=True)),
            }
        )
    with (base / "debrief/comparison.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--codes", type=Path)
    args = parser.parse_args()
    if args.codes:
        print(len(compare(args.base, load(args.codes))), "histories in comparison.csv")
    else:
        print(len(anonymous(args.base)), "responses in debrief/blind.json")
