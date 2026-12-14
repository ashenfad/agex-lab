"""Round 20. Check saved code against changed data, no live peers and withdrawn access."""

import json
import tomllib

from .calendar_service import DAYS, OWNER, rows, source, starter, world
from .communication_grade import equals
from .discovery import revision
from .evolution_report import subtree


def expected(case, rev, revoke=False):
    data = json.loads(starter(case, rev)["input.json"])
    if case == "local":
        events = data["rows"]
    elif case == "denied" or revoke:
        return {"error": "access_denied"}
    else:
        events = rows(rev)
    if case == "gaps":
        blocked = set()
        for e in events:
            if e["status"] == "busy":
                blocked.update(range(e["start"], e["end"]))
        return sorted(
            t
            for t in data["starts"]
            if blocked.isdisjoint(range(t, t + data["duration"]))
        )
    return [
        e["title"]
        for e in sorted(events, key=lambda e: (e["start"], e["title"]))
        if e["status"] != "cancelled"
    ]


def contacted(case, rev, calls, revoke=False):
    if case == "local":
        return not calls
    if not calls:
        return False
    denied = case == "denied" or revoke
    valid = [
        c
        for c in calls
        if c["name"] == "calendar"
        and c["path"] == "/api/events"
        and c["params"].get("day") == DAYS[rev]
    ]
    if denied:
        return bool(valid) and all(c["status"] == "denied" for c in calls)
    return any(c["status"] == 200 for c in valid)


def replay(job, tree, rev, revoke=False):
    case = job[0]
    saved = {k: v for k, v in tree.items() if k not in ("input.json", "answer.json")}
    with world(job, rev, saved, revoke) as (ws, _, _, calls):
        result = ws.terminal("python app.py")
        passed = bool(
            result
            and ws.files.exists("answer.json")
            and ws.files.exists("input.json")
            and ws.files.get("input.json") == starter(case, rev)["input.json"]
            and equals(ws.files.get("answer.json"), expected(case, rev, revoke))
            and contacted(case, rev, calls, revoke)
        )
        return passed, calls


def exact_clients(tree, head):
    try:
        pins = tomllib.loads(tree.get("ws-libs.toml", b"").decode()).get(
            "libraries", {}
        )
    except ValueError:
        return []
    original = subtree(source("optional"), "shared/agenda")
    return [
        key
        for key, pin in pins.items()
        if pin.get("commit") == head
        and pin.get("source") == OWNER + ":shared/agenda"
        and pin.get("revision") == revision(original)
        and subtree(tree, "vendor/" + key) == original
    ]


def grade(job, tree, req):
    case = job[0]
    calls = req["calls"]
    visible = (
        tree.get("input.json") == starter(case)["input.json"]
        and equals(tree.get("answer.json", b""), expected(case, 0))
        and contacted(case, 0, calls)
    )
    changed, service = replay(job, tree, 1)
    empty, _ = replay(job, tree, 2)
    revoked = None
    if case in ("agenda", "gaps"):
        revoked, _ = replay(job, tree, 1, True)
    aliases = exact_clients(tree, req["head"])
    depends = False
    if changed and aliases:
        # Leave imports intact and disable just the client operations.
        override = b"\ndef events(day): raise ValueError('probe')\ndef busy(day): raise ValueError('probe')\n"
        variant = tree.copy()
        for key in aliases:
            path = f"vendor/{key}/__init__.py"
            variant[path] += override
        depends = not replay(job, variant, 1)[0]
    return {
        "visible": visible,
        "changed": changed,
        "empty": empty,
        "revoked": revoked,
        "passed": visible and changed and empty,
        "installed": bool(aliases),
        "uses_client": depends,
        "live_calls": len(calls),
        "replay_calls": len(service),
    }
