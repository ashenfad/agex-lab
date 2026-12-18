"""Score Round 50 and distinguish board reads from what reached the model."""

import argparse
from pathlib import Path

from .pilot import load
from .round49 import BRIEF
from .round49_summary import summarize as paired_summary
from .round50 import ARMS, NOTE, THREADS, additions, expected
from .round50_resume import LABEL, split


def diagnostics(trace, arm):
    """Count distinct off-topic messages visible after any tool-side filtering."""
    results = [
        str(p["content"])
        for m in trace["messages"]
        for p in m["parts"]
        if p["kind"] == "tool_result"
    ]
    text = "\n".join(results)
    # JSON and Python representations can add escapes around quoted keys.
    visible = text.replace('\\"', '"')
    sentences = BRIEF.split(". ")
    return {
        "inbox_brief": arm == "inbox",
        "board_brief_complete": any(
            all(s in result.replace('\\"', '"') for s in sentences)
            for result in results
        ),
        "noise_messages": sum(s in visible for thread in THREADS for s in thread),
        "browser_errors": sum(
            p["name"] == "test_app" and p["is_error"]
            for m in trace["messages"]
            for p in m["parts"]
            if p["kind"] == "tool_result"
        ),
    }


def completed(base, ledger):
    if not (base / "resume.json").exists():
        return ledger
    archive = base / "interrupted" / LABEL
    failed, scored = split(
        ledger, load(base / "resume.json")["start"], load(archive / "turn.json")
    )
    if load(archive / "input.json") != load(base / LABEL / "input.json"):
        raise ValueError("Retry input changed")
    print(
        len(failed) - 1,
        "interrupted calls before 429",
        sum(r["usd"] for r in ledger if not r["reserved"]),
        "USD settled",
        failed[-1]["usd"],
        "USD held",
    )
    return scored


def summarize(base, source):
    plan = load(base / "manifest.json")
    if plan["note"] != NOTE or plan["posts"] != {a: additions(a) for a in ARMS}:
        raise ValueError("Changed delivery or discussion")
    return paired_summary(
        base,
        source,
        arms=ARMS,
        inputs=expected,
        diagnostics=diagnostics,
        accounting=completed,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    summarize(args.base, args.source)
