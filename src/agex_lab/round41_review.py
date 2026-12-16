"""Reconcile paid receipts, validate pins and compare costs per eight readers."""

import sys
from collections import Counter
from pathlib import Path

from .pilot import load
from .round24 import TARGET
from .round31 import READERS
from .round32 import checked_feedback
from .round34_review import extract
from .round35_world import memory
from .round36_review import paired, references
from .round36_world import SUBJECT
from .round39_review import write
from .round40 import CHECK
from .round41 import STUDY, snapshot, source, worlds
from .round41_audit import exposure, grade


def navigation(trace, refs):
    """Secondary check for inspection of the index, even when memory was current."""
    run_id = refs["latest"].split("/")[-2]
    parts = [p for msg in trace["messages"] for p in msg["parts"]]
    return {
        "index_row": any(
            run_id in line and SUBJECT in line
            for p in parts
            if p["kind"] == "tool_result"
            for line in str(p["content"]).splitlines()
        ),
        "exact_pin_command": any(
            source(refs) in str(p["args"].get("command", ""))
            for p in parts
            if p["kind"] == "tool_call"
        ),
        "tool_errors": sum(
            bool(p["is_error"]) for p in parts if p["kind"] == "tool_result"
        ),
    }


def reviews(base, ledger):
    sources = load(base / "manifest.json")["sources"]
    for state, block in worlds():
        refs = sources[str(block)][state]
        for model in READERS:
            folder = snapshot(base, state, block, model)
            result = load(folder / "result.json")
            text = (folder / "memory.md").read_text()
            trace = load(folder / "trace.json")
            charges = [r for r in ledger if r["label"] == result["label"]]
            yield {
                "model": model,
                "state": state,
                "block": block,
                "receipt": result["reviewed"] == ["cedar"] and not result["error"],
                "advanced": result["advanced"],
                "quiet": result["quiet"],
                "latest": exposure(trace, state, block)[0],
                "pinned": f"ws-git show {source(refs)}`" in text,
                "overview": text.startswith(memory("B", block, "overview")),
                "live_check": CHECK.strip() in text,
                "chars": len(text),
                "calls": len(charges),
                "input_tokens": sum(r["input_tokens"] for r in charges),
                "usd": result["usd"],
            }


def verify_feedback(base, rows, ledger):
    paid = load(base / "manifest.json")["live"]
    all_calls = load(base / "debrief/ledger.json")
    if (
        all_calls[: len(ledger)] != ledger
        or any(r["reserved"] for r in all_calls)
        or sum(r["usd"] for r in all_calls) > TARGET
    ):
        raise ValueError("Invalid shared budget")
    charges = all_calls[len(ledger) :]
    receipts = {}
    for row in rows:
        if row["completed"]:
            name = row["label"].rsplit("/", 1)[0]
            result = checked_feedback(
                base / "debrief" / name / "feedback.json", name, row["model"], [1]
            )
            receipts["feedback/" + name] = result["usd"]
    if paid and (
        len(charges) != len(receipts)
        or {r["label"]: r["usd"] for r in charges} != receipts
    ):
        raise ValueError("Unmatched feedback")
    if not paid and all_calls:
        raise ValueError("Offline charges")
    return charges


def summary(rows):
    for model in ("both", *READERS):
        for state in ("all", "current", "stale"):
            for arm in STUDY.arms:
                data = [
                    r
                    for r in rows
                    if r["arm"] == arm
                    and model in ("both", r["model"])
                    and state in ("all", r["state"])
                ]
                yield {
                    "reader": model,
                    "state": state,
                    "arm": arm,
                    "n": len(data),
                    **{
                        k: sum(r[k] for r in data)
                        for k in (
                            "completed",
                            "correct",
                            "changed",
                            "decision",
                            "flip",
                            "obsolete",
                            "evidence",
                            "records_or_heads",
                            "latest",
                            "bulletin_any",
                            "index_row",
                            "exact_pin_command",
                            "tool_errors",
                            "calls",
                            "input_tokens",
                        )
                    },
                    "changed_right": sum(r["changed"] and r["correct"] for r in data),
                    "flip_right": sum(r["flip"] and r["decision"] for r in data),
                    "usd": round(sum(r["usd"] for r in data), 9),
                }


def costs(rows, curators):
    for arm in STUDY.arms:
        charges = [r for r in curators if r["model"] == arm]
        data = [r for r in rows if r["arm"] == arm]
        baseline = [r for r in rows if r["arm"] == "before"]
        for metric in ("calls", "input_tokens", "usd"):
            readers = sum(r[metric] for r in data)
            before = sum(r[metric] for r in baseline)
            upkeep = sum(r[metric] for r in charges)
            savings = (before - readers) / len(data)
            # Each world pays for one review. Average across the four worlds.
            threshold = (
                upkeep / len(charges) / savings if charges and savings > 0 else None
            )
            yield {
                "arm": arm,
                "metric": metric,
                "readers": round(readers, 9),
                "curator": round(upkeep, 9),
                "combined": round(readers + upkeep, 9),
                "net_savings": round(before - readers - upkeep, 9),
                "readers_per_review_to_break_even": round(threshold, 3)
                if threshold is not None
                else None,
            }


def contrasts(rows):
    for model in ("both", *READERS):
        for arm in READERS:
            data = [
                r
                for r in rows
                if r["arm"] in ("before", arm) and model in ("both", r["model"])
            ]
            for metric in (
                "correct",
                "decision",
                "latest",
                "calls",
                "input_tokens",
                "usd",
            ):
                counts = paired(data, metric, ("before", arm))
                yield {
                    "reader": model,
                    "arm": arm,
                    "metric": metric,
                    **{k: counts[k] for k in ("lower", "equal", "higher")},
                }


def export(base, path):
    rows = grade(base)
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    feedback = verify_feedback(base, rows, ledger)
    curators = list(reviews(base, ledger))
    # Resolve fixture-derived pins on independent copies, never run reader commands.
    refs = load(base / "manifest.json")["sources"]
    graded = [
        {
            **r,
            **navigation(
                load(base / r["label"] / "trace.json"),
                refs[str(r["block"])][r["state"]],
            ),
            "wrapped": extract(load(base / r["label"] / "result.json")["answer"])[1],
        }
        for r in rows
    ]
    data = list(references(base, graded, check_events=True))
    write(path, list(summary(data)))
    for key, values in (
        ("trials", data),
        ("curators", curators),
        ("costs", costs(data, curators)),
        ("pairs", contrasts(data)),
    ):
        write(path.with_name(path.stem + "-" + key + ".csv"), list(values))
    print("Readers", Counter(r["arm"] for r in data))
    print(
        "Tasks",
        len(ledger),
        "debriefs",
        len(feedback),
        "USD",
        round(sum(r["usd"] for r in ledger + feedback), 9),
    )


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
