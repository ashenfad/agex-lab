"""Compare verified later rulings and separate reading effort from business outcomes."""

import re
import sys
from collections import defaultdict
from pathlib import Path

from .pilot import load
from .round36_review import counts, paired, references, verify
from .round38_review import memory, user_text
from .round39 import PATH
from .round39_review import BAD_ADDRESS, write
from .round40 import CHECK, DATE, NOTES, STUDY

MEASURES = (
    "index_command",
    "mounted_listing",
    "memory_heading",
    "cat_mount",
    "address_error",
    "bad_literal",
    "missing_local_memory",
    "empty_answer",
)


def observe(trace, arm):
    prompt = "\n".join(user_text(trace))
    for cue in (DATE, CHECK):
        if prompt.count(cue.strip()) != int(cue in NOTES[arm]):
            raise ValueError(f"Wrong cue for {arm}")
    prompt = re.sub(r"inbox:\d+", "inbox:", prompt.replace(DATE, "").replace(CHECK, ""))
    commands = []
    results = []
    for msg in trace["messages"]:
        for part in msg["parts"]:
            if part["kind"] == "tool_call":
                commands.append(str(part["args"].get("command", "")))
            if part["kind"] == "tool_result":
                results.append(str(part["content"]))
    return prompt, {
        **memory(trace),
        "index_command": any(
            "ws-git show cedar:.trace/index.md" in c for c in commands
        ),
        "mounted_listing": any(PATH in s for s in results),
        "bad_literal": any(BAD_ADDRESS.search(c) for c in commands),
        # Post-run diagnostic, separate from the Round 39 ws-git checks.
        "missing_local_memory": any(
            re.search(r"(?:shared|commons)/memory/?.*No such file or directory", s)
            for s in results
        ),
    }


def annotate(base, grades):
    groups = defaultdict(dict)
    for r in grades:
        folder = base / r["label"]
        text, extra = observe(load(folder / "trace.json"), r["arm"])
        meta = load(folder / "input.json")
        if any(
            cue.strip() in meta[part]
            for cue in (DATE, CHECK)
            for part in ("terminal", "system", "prompt")
        ):
            raise ValueError("Cue outside the watch")
        key = (r["model"], r["state"], r["block"], r["task"])
        groups[key][r["arm"]] = (meta, text)
        answer = load(folder / "result.json")["answer"]
        yield {**r, **extra, "empty_answer": not (answer or "").strip()}
    for key, by_arm in groups.items():
        if set(by_arm) != set(NOTES) or any(
            v != by_arm["pin"] for v in by_arm.values()
        ):
            raise ValueError(f"Unmatched inputs for {key}")


def summary(rows):
    for model in ("both", "sol", "deepseek"):
        for state in ("all", "current", "stale"):
            for arm in NOTES:
                data = [
                    r
                    for r in rows
                    if model in ("both", r["model"])
                    and state in ("all", r["state"])
                    and arm == r["arm"]
                ]
                yield {
                    "model": model,
                    "state": state,
                    "arm": arm,
                    **counts(data),
                    **{k: sum(r[k] for r in data) for k in MEASURES},
                }


def contrasts(rows):
    for state in ("all", "current", "stale"):
        for a, b in (
            ("pin", "date"),
            ("check", "both"),
            ("pin", "check"),
            ("date", "both"),
        ):
            subset = [
                r for r in rows if r["arm"] in (a, b) and state in ("all", r["state"])
            ]
            for metric in (
                "latest",
                "correct",
                "decision",
                "obsolete",
                "calls",
                "input_tokens",
                "usd",
            ):
                change = paired(subset, metric, (a, b))
                yield {
                    "state": state,
                    "baseline": a,
                    "variant": b,
                    "metric": metric,
                    **{k: change[k] for k in ("lower", "equal", "higher")},
                }


def export(base, path):
    grades, tasks, feedback = verify(base, STUDY)
    rows = list(annotate(base, references(base, grades, check_events=True)))
    write(path, list(summary(rows)))
    write(path.with_name(path.stem + "-trials.csv"), rows)
    write(path.with_name(path.stem + "-pairs.csv"), list(contrasts(rows)))
    for name, ledger in (
        ("tasks", tasks),
        ("debriefs", feedback),
        ("total", tasks + feedback),
    ):
        print(name, len(ledger), round(sum(c["usd"] for c in ledger), 7))


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
