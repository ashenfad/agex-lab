"""Pair the mounted follow-ups with the original five Round 3 conditions."""

import json

from .ecosystem import ARMS, KINDS
from .interfaces import digest
from .mounted import LOCAL, REMOTE
from .pilot import load
from .returning import Job
from .returning_report import fraction, paired, records


def shown(trace, body):
    """File accesses include grep scans. Check separately for full text in tool results."""
    return any(
        body in part["content"]
        for message in trace["messages"]
        for part in message["parts"]
        if part["kind"] == "tool_result"
    )


def mounted_records(source, base):
    manifest = load(base / "manifest.json")
    if (
        manifest.get("study") != "mounted-pointer"
        or manifest["source"] != digest((source / "manifest.json").read_bytes())
        or manifest["parents"] != load(source / "parents.json")
        or manifest["publication"] != load(source / "publication.json")
    ):
        raise ValueError("Mismatched original study or setup")
    for row in records(base, parents=source):
        job = Job(row["model"], "resume", row["project"], row["kind"], row["arm"])
        original = load(source / job.label / "request.json")
        original["primer"] = original["primer"].replace(REMOTE, LOCAL)
        if row["arm"] != "pointer" or original != load(
            base / job.label / "request.json"
        ):
            raise ValueError(f"Unmatched pointer trial {job.label}")
        events = load(base / job.label / "events.json")
        local = any(e["command"] == "mount-read" and e["bytes"] > 0 for e in events)
        yield {
            **row,
            "arm": "mounted",
            "shown": shown(
                load(base / job.label / "trace.json"),
                manifest["publication"]["changelog.md"],
            ),
            "previous_shown": shown(
                load(source / job.label / "trace.json"),
                manifest["publication"]["changelog.md"],
            ),
            "local": local,
            "remote": row["changelog"],
            "changelog": row["changelog"] or local,
        }


def key(row):
    return row["model"], row["project"], row["kind"]


def summarize(source, base):
    current = list(mounted_records(source, base))
    (base / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in current))
    completed = {key(r) for r in current if r["passed"] is not None}
    previous = [
        r for r in records(source) if key(r) in completed and r["passed"] is not None
    ]
    rows = previous + [r for r in current if r["passed"] is not None]
    print(
        f"Matched tasks: {len(completed)}. Reads include successful local and remote access."
    )
    print(
        "Arm           "
        + "".join(f"{k:>11}" for k in KINDS)
        + "     total    reads   actions     USD"
    )
    for arm in (*ARMS, "mounted"):
        group = [r for r in rows if r["arm"] == arm]
        cells = [
            fraction([r for r in group if r["kind"] == kind], "passed")
            for kind in KINDS
        ]
        print(
            f"{arm:14}"
            + "".join(f"{s:>11}" for s in cells)
            + f"{fraction(group, 'passed'):>10} {fraction(group, 'changelog'):>8} "
            + f"{sum(r['actions'] for r in group):9} {sum(r['usd'] for r in group):.5f}"
        )
    print(
        f"Mounted arm: local {fraction(current, 'local')}, remote {fraction(current, 'remote')}"
    )
    print(
        f"Full changelog in tool output: {fraction(current, 'previous_shown')} original, {fraction(current, 'shown')} mounted"
    )
    for model in load(base / "manifest.json")["models"]:
        group = [r for r in rows if r["model"] == model]
        p = paired(group, "mounted", "pointer")
        print(
            f"{model} vs original pointer: {p.total()} pairs, {p[False, True]} wins, "
            f"{p[True, False]} losses, {p[True, True] + p[False, False]} ties"
        )
    old = {key(r): r for r in previous if r["arm"] == "pointer"}
    for row in current:
        if key(row) in completed:
            prior = old[key(row)]
            if prior["passed"] != row["passed"]:
                print("/".join(key(row)), prior["outcome"], "->", row["outcome"])
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    print(
        f"{len(ledger)} requests, {sum(c['reserved'] for c in ledger)} unresolved reservations"
    )
