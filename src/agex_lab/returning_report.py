"""Analyze completed follow-ups separately from opening and curation costs."""

import json
from collections import Counter

from .ecosystem import ADDITIONS, ARMS, BEFORE, BULLETIN, KINDS, SERVICES, WORK
from .pilot import load
from .report import terminal_signals
from .returning import Job


def access(events, resource):
    """Count successful reads. Calling the directory or viewing a tree is not use."""
    files = []
    services = []
    queries = []
    for e in events:
        args = e["args"]
        if "query" in e:
            queries.append(e["query"])
        if len(args) != 2 or e.get("exit") != 0:
            continue
        if e["command"] == "ws-git" and args[0] == "show":
            name, _, path = args[1].partition(":")
            if path and not path.endswith("/"):
                files.append(name + ":" + path.removeprefix("./"))
        if e["command"] == "ws-service" and args[0] == "get":
            services.append(args[1])
    target = None
    if resource:
        if resource in SERVICES:
            target = resource in services
        else:
            project = BEFORE.get(resource) or ADDITIONS[resource]
            target = resource + ":" + project.entry in files
    return {
        "activity": bool(events),
        "directory": any(e["command"] == "ws-sessions" for e in events),
        "changelog": BULLETIN + ":changelog.md" in files,
        "orientation": BULLETIN + ":orientation.md" in files,
        "target": target,
        "files": files,
        "services": services,
        "queries": queries,
        "errors": sum(bool(e.get("exit") or e.get("error")) for e in events),
    }


def records(base, *, parents=None):
    for path in sorted(base.glob("resume/*/*/*/*/result.json")):
        folder = path.parent
        _, model, project, kind, arm = folder.relative_to(base).parts
        parent_folder = (parents or base) / Job(model, "start", project).label
        parent = load(parent_folder / "trace.json")["run_id"]
        if load(folder / "request.json")["parent"] != parent:
            raise ValueError(f"Unexpected parent for {folder}")
        score = load(folder / "grade.json") if (folder / "grade.json").exists() else {}
        outcome = load(path)
        trace = load(folder / "trace.json")
        attempts = [
            str(part["args"])
            for m in trace["messages"]
            for part in m["parts"]
            if part["kind"] == "tool_call"
        ]
        yield {
            "changelog_attempt": any("changelog.md" in a for a in attempts),
            "model": model,
            "project": project,
            "kind": kind,
            "arm": arm,
            "parent": parent,
            "status": outcome["status"],
            "actions": len(outcome["tools"]),
            "requests": outcome["requests"],
            "usd": outcome["usd"],
            "elapsed": outcome["elapsed"],
            "usage": outcome["usage"],
            "prior_activity": bool(load(parent_folder / "events.json")),
            "passed": score.get("passed"),
            "outcome": score.get("outcome", "ungraded"),
            "intact": score.get("intact"),
            **access(
                load(folder / "events.json"), WORK[project].followups[kind].resource
            ),
            **terminal_signals(trace),
        }


def paired(rows, arm, control):
    scores = {
        (r["project"], r["model"], r["kind"], r["arm"]): r["passed"]
        for r in rows
        if r["passed"] is not None
    }
    return Counter(
        (scores[p, m, k, control], passed)
        for (p, m, k, a), passed in scores.items()
        if a == arm and (p, m, k, control) in scores
    )


def fraction(rows, key):
    values = [r[key] for r in rows if r[key] is not None]
    return f"{sum(values)}/{len(values)}" if values else "-"


def summarize(base):
    if load(base / "manifest.json").get("study") != "returning":
        raise ValueError("Expected a returning-session study")
    all_rows = list(records(base))
    (base / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in all_rows))
    rows = [r for r in all_rows if r["passed"] is not None]
    print(
        "Arm           "
        + "".join(f"{k:>11}" for k in KINDS)
        + "     total   log read  target  actions     USD"
    )
    for arm in ARMS:
        block = [r for r in rows if r["arm"] == arm]
        cells = [
            fraction([r for r in block if r["kind"] == k], "passed") for k in KINDS
        ]
        print(
            f"{arm:14}"
            + "".join(f"{c:>11}" for c in cells)
            + f"{fraction(block, 'passed'):>10} {fraction(block, 'changelog'):>10} {fraction(block, 'target'):>7} "
            + f"{sum(r['actions'] for r in block):8} {sum(r['usd'] for r in block):.5f}"
        )
    print(
        "Matched wins and losses on tasks requiring a service or an existing reference"
    )
    required = [r for r in rows if r["kind"] in ("new", "existing")]
    for arm, control in [(a, "silent") for a in ARMS[1:]] + [
        ("digest", "pointer"),
        ("orientation", "digest"),
    ]:
        p = paired(required, arm, control)
        print(
            f"{arm} vs {control} over {p.total()} pairs +{p[False, True]} -{p[True, False]}"
        )
    print("Optional helper reads and cross-session activity on unrelated tasks")
    for arm in ARMS:
        optional = [r for r in rows if r["kind"] == "optional" and r["arm"] == arm]
        unrelated = [r for r in rows if r["kind"] == "unrelated" and r["arm"] == arm]
        print(
            f"{arm:14} {fraction(optional, 'target'):>6} {fraction(unrelated, 'activity'):>6}"
        )
    ledger = base / "ledger.json"
    calls = load(ledger) if ledger.exists() else []
    setup = sum(c["usd"] for c in calls if not c["label"].startswith("resume/"))
    print(
        f"{len(rows)} graded follow-ups, {len(all_rows) - len(rows)} ungraded. "
        f"{len(calls)} requests, USD {sum(c['usd'] for c in calls):.5f} estimated "
        f"(including {setup:.5f} setup and {sum(c['reserved'] for c in calls)} unresolved reservations)"
    )
