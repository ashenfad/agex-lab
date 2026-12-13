"""Model-free analysis of completed and interrupted interface trials."""

import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

from .interfaces import ARMS, SUITES
from .pilot import load, restore_files
from .runner import save
from .scenarios import CASES, grade_native, native_prompt


def observations(events, rows, expected):
    """Distinguish command calls, successful source reads and submitted answers."""
    entries = {r["id"] for r in rows}
    commands = [e for e in events if e["command"] == "ws-sessions"]
    queries = [
        {"query": e["query"], "results": e["results"]} for e in commands if "query" in e
    ]
    opened = []
    for e in events:
        args = e["args"]
        if (
            e["command"] != "ws-git"
            or e.get("exit") != 0
            or len(args) != 2
            or args[0] != "show"
        ):
            continue
        name, _, path = args[1].partition(":")
        if name in entries and PurePosixPath(path).suffix == ".py":
            opened.append({"id": name, "path": path})
    hits = {item["id"] for item in opened}
    first = queries[0]["results"] if queries else []
    return {
        "commands": len(commands),
        "errors": sum("error" in e for e in commands),
        "long": any("--long" in e["args"] for e in commands),
        "info": any(e["args"][:1] == ["info"] for e in commands),
        "json": any("--json" in e["args"] for e in commands),
        "queries": queries,
        "first_query_all": set(expected) <= set(first)
        if queries and expected
        else None,
        "sources": opened,
        "opened_all": set(expected) <= hits if expected else None,
        "other_source": bool(hits - set(expected)) if expected is not None else None,
    }


def terminal_signals(trace):
    """Count diagnostics at the tool boundary, including commands rejected by the shell."""
    commands = []
    observations = []
    for message in trace["messages"]:
        for part in message["parts"]:
            if part.get("name") != "terminal":
                continue
            if part["kind"] == "tool_call":
                commands.append(part["args"].get("command", ""))
            if part["kind"] == "tool_result":
                observations.extend(part["content"].splitlines())
    return {
        "grep_attempt": any(re.search(r"(?:^|[|;])\s*grep\b", cmd) for cmd in commands),
        "jq_attempt": any(re.search(r"(?:^|[|;])\s*jq\b", cmd) for cmd in commands),
        "jq_errors": sum(line.startswith("jq:") for line in observations),
        "shell_parse_errors": sum(
            line.startswith("parse error:") for line in observations
        ),
        "truncated": sum(line == "[output truncated]" for line in observations),
    }


def selection_matches(trace, expected):
    """Secondary diagnostic. Ignore prose following a leading JSON array."""
    last = trace["messages"][-1]
    if last["role"] != "assistant":
        return None
    text = "".join(p["text"] for p in last["parts"] if p["kind"] == "text")
    try:
        selected, _ = json.JSONDecoder().raw_decode(
            text.strip().removeprefix("```json").strip()
        )
    except (ValueError, RecursionError):
        return None
    if isinstance(selected, list) and all(isinstance(x, str) for x in selected):
        return sorted(selected) == expected
    return None


def records(base, *, rescore_native=False):
    for path in sorted(base.glob("*/*/*/*/*/result.json")):
        folder = path.parent
        suite, model, case, size, arm = folder.relative_to(base).parts
        result = load(path)
        request = load(folder / "request.json")
        events = load(folder / "events.json")
        grade = load(folder / "grade.json") if (folder / "grade.json").exists() else {}
        expected = request["expected_ids"]
        trace = load(folder / "trace.json")
        if rescore_native and suite in ("find", "apply") and grade:
            # Preserve the original grade when correcting the answer key.
            fixture = CASES[case]
            if native_prompt(fixture, suite == "find") != request["prompt"]:
                raise ValueError(f"Prompt differs for {folder}")
            output, trace = restore_files(folder)
            revised = grade_native(fixture, expected, suite == "find", trace, output)
            save(folder / "rescore.json", revised)
            if grade != revised:
                print(
                    "Revised",
                    folder.relative_to(base),
                    grade["passed"],
                    "->",
                    revised["passed"],
                )
        rescored = suite in ("find", "apply") and (folder / "rescore.json").exists()
        if rescored:
            grade = load(folder / "rescore.json")
        yield {
            "rescored": rescored,
            "suite": suite,
            "model": model,
            "case": case,
            "size": int(size),
            "arm": arm,
            "status": result["status"],
            "requests": result["requests"],
            "actions": len(result["tools"]),
            "elapsed": result["elapsed"],
            "usd": result["usd"],
            "usage": result["usage"],
            "expected_ids": expected,
            "passed": grade.get("passed"),
            "selection_matches": selection_matches(trace, expected)
            if suite == "find"
            else None,
            "grade": grade,
            **observations(events, request["catalog"], expected),
            **terminal_signals(trace),
        }


def pairs(rows, baseline):
    """Compare on matching tasks and models, excluding unavailable grades."""

    def key(r):
        return (r["model"], r["case"])

    controls = {
        key(r): r["passed"]
        for r in rows
        if r["arm"] == baseline and r["passed"] is not None
    }
    for arm in ARMS:
        if arm == baseline:
            continue
        matched = [
            (controls[key(r)], r["passed"])
            for r in rows
            if r["arm"] == arm and r["passed"] is not None and key(r) in controls
        ]
        if matched:
            wins = matched.count((False, True))
            losses = matched.count((True, False))
            yield f"{arm} vs {baseline} ({len(matched)} paired) +{wins} -{losses}"


def summarize(base, *, rescore_native=False):
    if "protocol" not in load(base / "manifest.json"):
        raise ValueError("Expected an interfaces run")
    rows = list(records(base, rescore_native=rescore_native))
    (base / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    groups = defaultdict(list)
    for r in rows:
        groups[r["suite"], r["size"]].append(r)
    print(
        "suite     size arm         passed   ls/info/search   query   source   actions    USD"
    )
    for suite, size in sorted(groups, key=lambda k: (SUITES.index(k[0]), k[1])):
        block = groups[suite, size]
        for arm in ARMS:
            cells = [r for r in block if r["arm"] == arm and r["passed"] is not None]
            if not cells:
                continue
            score = f"{sum(r['passed'] for r in cells)}/{len(cells)}"
            activity = [
                sum(bool(r[k]) for r in cells)
                for k in ("commands", "queries", "sources")
            ]
            print(
                f"{suite:9} {size:4} {arm:10} {score:>7} {activity[0]:16} {activity[1]:7} {activity[2]:8} "
                f"{sum(r['actions'] for r in cells):9} {sum(r['usd'] for r in cells):.5f}"
            )
        baseline = "short" if suite == "find" else "isolated"
        direct = list(pairs(block, baseline))
        direct.extend(
            line for line in pairs(block, "rich") if line.startswith("search ")
        )
        if direct:
            print("  " + "   ".join(direct))
    if any(row["rescored"] for row in rows):
        print(
            f"Using saved rescores for {sum(row['rescored'] for row in rows)} native trials"
        )
    ledger = base / "ledger.json"
    calls = load(ledger) if ledger.exists() else []
    print(
        f"{len(rows)} trials recorded, {sum(r['passed'] is None for r in rows)} ungraded, "
        f"{len(calls)} requests, USD {sum(c['usd'] for c in calls):.5f} estimated including "
        f"{sum(c['reserved'] for c in calls)} unresolved reservations"
    )
