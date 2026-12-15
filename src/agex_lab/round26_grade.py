"""Offline evidence for Round 26. Separate directory visibility from actual tool use."""

import argparse
import re
from collections import defaultdict
from pathlib import Path

from .native_workplace import IDS
from .pilot import load
from .round25 import reply
from .round26 import ARMS, COMMON, TASKS, order
from .runner import save
from .workplace import OWNERS
from .workplace_trial import tree_at

REAL = {IDS[name] for name in OWNERS}


def analyze(folder):
    request = load(folder / "request.json")
    result = load(folder / "result.json")
    trace = load(folder / "trace.json")
    aliases = {r["name"]: r["id"] for r in request["listings"]}
    finals = reply(folder) if result["status"] == "completed" else ""
    calls = []
    ids = set()
    failures = []
    for m in trace["messages"]:
        for part in m["parts"]:
            tool = part.get("name")
            if m["role"] == "assistant" and tool in ("terminal", "run_python"):
                args = part["args"]
                code = args.get("command", args.get("code", ""))
                if any(
                    term in code
                    for term in ("commons", "ws-service", "ws-sessions", "ws-git")
                ):
                    calls.append(code)
            if m["role"] == "tool":
                text = part["content"]
                if tool in ("terminal", "run_python"):
                    ids.update(re.findall(r"\bproject-\d+\b", text))
                if part.get("is_error"):
                    failures.append([tool, text[-275:]])
    tree = tree_at(folder)

    def mentions(name):
        return bool(re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", finals))

    return {
        "completed": result["status"] == "completed",
        "requests": result["requests"],
        "usd": result["usd"],
        "visible": sorted(set(aliases.values()) & REAL),
        "searched": any(re.search(r"\bws-commons\s+search\b", s) for s in calls),
        "inspected": any("commons" in s for s in calls),
        "returned": sorted(ids & REAL),
        "other_ids": sorted(ids - REAL),
        "owner_refs": sorted(
            {
                v
                for k, v in aliases.items()
                if v in REAL and (mentions(v) or mentions(k))
            }
        ),
        "bindings": result["bindings"],
        "writes": result["live_writes"],
        "html": "app/index.html" in tree,
        "calls": calls,
        "errors": failures,
        "final": finals,
    }


def evaluate(base):
    rows = {}
    groups = defaultdict(list)
    for model, arm, task in order():
        folder = base / model / f"{arm}-{task}" / "dashboard/build"
        if not (folder / "result.json").exists():
            continue
        req = load(folder / "request.json")
        policy, oriented = ARMS[arm]
        brief = base / model / "brief" / policy
        assert req["listings"] == load(brief / "directory.json")
        assert not req["before"] and not req["prior"]
        assert req["prompt"] == TASKS[task] + COMMON
        overview = "\nWorkspace overview\n" + load(brief / "output.json")["text"]
        system = req["system"]
        if oriented:
            assert overview in system
            system = system.replace(overview, "", 1)
        groups[model, task, policy].append((system, req["tools"]))
        row = analyze(folder)
        key = f"{model}/{arm}/{task}"
        rows[key] = row
        print(
            key,
            *(int(row[k]) for k in ("completed", "searched", "inspected")),
            len(row["visible"]),
            len(row["returned"]),
            len(row["owner_refs"]),
            row["requests"],
            round(row["usd"], 3),
        )
    for group in groups.values():
        assert all(entry == group[0] for entry in group)
    save(base / "observations.json", rows)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    evaluate(args.base)
