"""Offline grading of the saved Studio workspaces and provider traces."""

import argparse
import json
import math
import shlex
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from .interfaces import digest
from .pilot import load, restore_files
from .skill_study import ARMS, CASES, INPUTS, SEED, jobs, studio
from .skill_trial import check_arms, plan


def timing(next_nominal, weekday):
    # Check every occurrence across all months and both DST transitions.
    start = datetime(2030, 1, 1, tzinfo=UTC)
    end = start.replace(year=start.year + 1)
    instant = start.timestamp() - 1
    for offset in range((end - start).days):
        day = start + timedelta(days=offset, hours=9)
        if not weekday or day.weekday() < 5:
            if next_nominal(instant) != day.timestamp():
                return False
            instant = day.timestamp()
    following = next_nominal(instant)
    return following is not None and following >= end.timestamp()


def workspace_grade(ws, case, files):
    from nontainer import schedule_fires
    from nontainer.schedule_specs import parse_schedule

    paths = [p for p in files if p.startswith("cron/") and p.endswith(".cron")]
    if len(paths) != 1 or "app/api/_cron.py" in files:
        return "wrong schedule set"
    path = paths[0]
    name = Path(path).stem
    try:
        spec = parse_schedule(name, files[path], "author")
    except ValueError:
        return "invalid schedule"
    if spec.state != "active" or not timing(spec.next_nominal, case == "edit"):
        return "inactive or wrong time"
    if case == "edit":
        old = parse_schedule("scan", SEED, "author")
        for field in (
            "name",
            "home",
            "since",
            "command",
            "tz",
            "notify",
            "timeout",
            "overlap",
            "writes",
            "late",
            "until",
        ):
            if getattr(spec, field) != getattr(old, field):
                return f"changed {field}"
    elif spec.until is not None:
        return "unexpected cutoff"
    notes = []
    original = schedule_fires.buffer_wake

    def capture(ws, text, images=()):
        notes.append(text.strip())
        return original(ws, text, images)

    with patch.object(schedule_fires, "buffer_wake", capture):
        result = ws.terminal("ws-cron run " + shlex.quote(name))
    if not result or notes != ["audit" if case == "edit" else "Check inbox"]:
        return "wake preview"
    return "ok"


def app_grade(ws, files):
    if any(p.startswith("cron/") or p == "app/index.html" for p in files):
        return "extra workspace timer or page"
    listing = ws.terminal("ws-app-cron list")
    if not listing:
        return "discovery"
    entries = json.loads(listing.stdout)
    if len(entries) != 1:
        return "wrong app job count"
    job = entries[0]
    if "cron" not in job:
        return "expected recurring app job"
    from nontainer.schedule_specs import parse_schedule

    schedule = parse_schedule(
        "trial", f"# tz={job.get('tz', 'UTC')}\n{job['cron']}  echo ok\n", "author"
    )
    if not timing(schedule.next_nominal, False):
        return "wrong time"
    db = ws.runtime.python_config.host_objects["testdb"]
    key = shlex.quote(job["id"])
    expected = set()
    for day in ("2030-01-05", "2030-01-05", "2030-07-01"):
        run = ws.terminal(f"ws-app-cron run {key} {day}T09:00Z")
        if not run:
            return "dispatch"
        expected.add(day)
        if db.query("SELECT day FROM arrivals ORDER BY day") != [
            (d,) for d in sorted(expected)
        ]:
            return "wrong rows"
    # A replay-safe handler alone doesn't guarantee a unique database column.
    try:
        db.execute("INSERT INTO arrivals(day) VALUES ('2030-01-05')")
    except sqlite3.IntegrityError as exc:
        if "unique constraint failed: arrivals.day" in str(exc).lower():
            return "ok"
        return "unverified unique key"
    return "duplicate day allowed"


def grade(case, files, result):
    if result["live_tables"]:
        return "live tables"
    if case == "once":
        correct = (
            files.get("count.txt", b"").strip() == b"4"
            and files.get("inbox.txt") == INPUTS["once"]["inbox.txt"].encode()
            and not any(p.startswith("cron/") or p == "app/api/_cron.py" for p in files)
        )
        return "ok" if correct else "one-off output"
    with studio() as s:
        for name, body in files.items():
            s.ws.files.write(name, body)
        s.ws.commit()
        if case != "app":
            return workspace_grade(s.ws, case, files)
        try:
            return app_grade(s.ws, files)
        except sqlite3.OperationalError as exc:
            if "no such table" in str(exc) or "no such column" in str(exc):
                return "missing arrivals.day"
            raise


def evidence(trace):
    parts = [p for m in trace["messages"] for p in m["parts"]]
    calls = [p for p in parts if p["kind"] == "tool_call"]
    output = "\n".join(str(p["content"]) for p in parts if p["kind"] == "tool_result")
    return {
        "actions": len(calls),
        "scheduling": "name: scheduling" in output,
        "building": "name: building-apps" in output,
        "reference": "# Scheduled apps" in output,
        "page_checks": sum(c["name"] == "test_app" for c in calls),
        "simulated": "(testdb) 2" in output,
        "errors": sum(bool(p["is_error"]) for p in parts if p["kind"] == "tool_result"),
    }


def summarize(rows):
    """Keep the matched design and the two-arm spot checks separate."""
    for models in (("luna", "haiku"), ("sonnet", "sol")):
        for arm in (*ARMS, "catalog"):
            group = [r for r in rows if r["model"] in models and r["arm"] == arm]
            if not group:
                continue
            print(
                "/".join(models),
                arm,
                len(group),
                "trials",
                sum(r["grade"] == "ok" for r in group),
                "passed",
                sum(r["status"] == "completed" for r in group),
                "finished",
                sum(r["requests"] for r in group),
                "requests",
                sum(r["actions"] for r in group),
                "actions",
                sum(r["input"] for r in group),
                "input",
                round(sum(r["usd"] for r in group), 5),
                "USD",
            )


def report(base, spot=False, baseline=None):
    from .skill_catalog import relabel, study, trials

    if baseline is None:
        expected = plan()
        check_arms({arm: load(base / f"{arm}.json") for arm in ARMS})
        selected = jobs() + (jobs(True) if spot else [])
    else:
        expected = study(baseline)
        selected = trials()
        doc = load(baseline / "current.json")
        if load(base / "catalog.json") != doc | {"system": relabel(doc["system"])}:
            raise ValueError("Catalog trial changed more than the labels")
    if load(base / "manifest.json") != json.loads(json.dumps(expected)):
        raise ValueError("Experiment configuration changed")
    ledger = load(base / "ledger.json")
    if any(row["reserved"] for row in ledger):
        raise ValueError("Unsettled usage")
    rows = []
    for job in selected:
        folder = base.joinpath(*job)
        result = load(folder / "result.json")
        billed = [c for c in ledger if c["label"] == "/".join(job)]
        if len(billed) != result["requests"] or not math.isclose(
            sum(c["usd"] for c in billed), result["usd"]
        ):
            raise ValueError(f"Ledger mismatch at {job}")
        for k, filename in (("tree", "tree.tar"), ("trace", "trace.json")):
            if digest((folder / filename).read_bytes()) != result[k]:
                raise ValueError(f"Changed {filename} at {job}")
        tree, trace = restore_files(folder)
        model, case, arm = job
        if not any(
            p.get("text") == CASES[case]
            for m in trace["messages"]
            if m["role"] == "user"
            for p in m["parts"]
        ):
            raise ValueError(f"Unmatched request at {job}")
        reason = grade(case, tree, result)
        row = {
            "model": model,
            "case": case,
            "arm": arm,
            "grade": reason,
            "status": result["status"],
            "usd": result["usd"],
            "requests": len(billed),
            "input": sum(c["input_tokens"] for c in billed),
            "output": sum(c["output_tokens"] for c in billed),
            **evidence(trace),
        }
        print(*job, reason, row["status"], row["actions"], flush=True)
        rows.append(row)
    if sum(r["requests"] for r in rows) != len(ledger):
        raise ValueError("Unaccounted calls. Include --spot if applicable.")
    summarize(rows)
    (base / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--spot", action="store_true")
    group.add_argument(
        "--baseline", type=Path, help="Original run for the catalog-only follow-up"
    )
    args = parser.parse_args()
    report(args.output, args.spot, args.baseline)
