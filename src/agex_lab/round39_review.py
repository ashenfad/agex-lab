"""Verify four matched reader inputs and measure observed changes in tool use."""

import csv
import re
from collections import defaultdict
from pathlib import Path

from .pilot import load
from .round36_review import counts, paired, references, verify
from .round38_review import memory, user_text
from .round39 import ARMS, HINT, PATH, PLAIN, READ, STUDY

# Literal attempts are useful even when the reader sends stderr to /dev/null.
# Dynamic shell expansions and redirects are not interpreted.
BAD_ADDRESS = re.compile(
    r"""\bws-git\s+(?:ls-tree|ls|log|show)\s+(?:-\S+\s+)*['"]?"""
    r"""(?:memory(?=[:@\s'";|&]|$)|\.memory:MEMORY\.md\b)"""
)
MEASURES = (
    "address_error",
    "unknown_memory",
    "wrong_root",
    "bad_literal",
    "bad_unreported",
    "watch_read",
    "watch_return",
    "watch_after_error",
    "read_after_error",
    "cat_mount",
    "show_source",
    "memory_heading",
    "listing_seen",
    "path_seen",
    "bad_before_listing",
    "empty_answer",
)


def observe(trace, arm):
    """Check the delivered event. Count listing exposure only in tool results."""
    data = memory(trace)
    prompt = "\n".join(user_text(trace))
    hint = arm in ("watch", "both")
    path = arm in ("listing", "both")
    if prompt.count(HINT) != hint or prompt.count(READ) != hint:
        raise ValueError("Unexpected watch instruction")
    prompt = re.sub(r"inbox:\d+", "inbox:", prompt.replace(HINT + "\n", ""))
    commands = {}
    attempted = seen = before = returned = False
    had_error = watch_after_error = read_after_error = False
    for message in trace["messages"]:
        for p in message["parts"]:
            if p["kind"] == "tool_call":
                cmd = str(p["args"].get("command", ""))
                commands[p["call_id"]] = cmd
                if BAD_ADDRESS.search(cmd):
                    attempted = True
                    before |= not seen
            if p["kind"] != "tool_result":
                continue
            result = str(p["content"])
            cmd = commands.get(p["call_id"], "")
            if PATH in result and not path:
                raise ValueError("Unexpected mount in listing")
            if "ws-commons ls" in cmd and (PATH if path else PLAIN) in result:
                seen = True
            # Count recovery only after an earlier tool result, not within a
            # single shell batch whose commands were decided together.
            if "# Around the workspace" in result:
                read_after_error |= had_error
                if "ws-watch read" in cmd:
                    returned = True
                    watch_after_error |= had_error
            had_error |= memory({"messages": [{"parts": [p]}]})["address_error"]
    return prompt, {
        **data,
        "bad_literal": attempted,
        "bad_unreported": attempted and not data["address_error"],
        "watch_return": returned,
        "watch_after_error": watch_after_error,
        "read_after_error": read_after_error,
        "listing_seen": seen,
        "path_seen": seen and path,
        "bad_before_listing": before,
    }


def annotate(base, rows):
    inputs = defaultdict(dict)
    for row in rows:
        folder = base / row["label"]
        prompt, observations = observe(load(folder / "trace.json"), row["arm"])
        inputs[row["model"], row["state"], row["block"], row["task"]][row["arm"]] = (
            load(folder / "input.json"),
            prompt,
        )
        answer = load(folder / "result.json")["answer"]
        yield {**row, **observations, "empty_answer": not (answer or "").strip()}
    for key, by_arm in inputs.items():
        if set(by_arm) != set(ARMS) or any(
            v != by_arm["control"] for v in by_arm.values()
        ):
            raise ValueError(f"Unmatched inputs for {key}")


def summary(rows):
    for model in ("both", "sol", "deepseek"):
        for arm in ARMS:
            data = [
                r for r in rows if r["arm"] == arm and model in ("both", r["model"])
            ]
            yield {
                "model": model,
                "arm": arm,
                **counts(data),
                **{key: sum(r[key] for r in data) for key in MEASURES},
            }


def contrasts(rows):
    for model in ("both", "sol", "deepseek"):
        for a, b in (
            ("control", "watch"),
            ("listing", "both"),
            ("control", "listing"),
            ("watch", "both"),
        ):
            subset = [
                r for r in rows if r["arm"] in (a, b) and model in ("both", r["model"])
            ]
            for metric in (
                "address_error",
                "bad_literal",
                "watch_read",
                "cat_mount",
                "memory_heading",
                "correct",
                "decision",
                "latest",
                "calls",
                "input_tokens",
            ):
                diff = paired(subset, metric, (a, b))
                yield {
                    "model": model,
                    "baseline": a,
                    "variant": b,
                    "metric": metric,
                    **{key: diff[key] for key in ("lower", "equal", "higher")},
                }


def write(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def export(base, path):
    grades, tasks, feedback = verify(base, STUDY)
    rows = list(annotate(base, references(base, grades, check_events=True)))
    write(path.with_name(path.stem + "-trials.csv"), rows)
    write(path.with_name(path.stem + "-pairs.csv"), list(contrasts(rows)))
    write(path, list(summary(rows)))
    for name, ledger in (
        ("tasks", tasks),
        ("debriefs", feedback),
        ("total", tasks + feedback),
    ):
        print(name, len(ledger), round(sum(c["usd"] for c in ledger), 7))


if __name__ == "__main__":
    import sys

    export(Path(sys.argv[1]), Path(sys.argv[2]))
