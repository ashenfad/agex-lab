"""Regrade Round 10/11 with the active SDKs, including saved CLI and test replays."""

import argparse
import json
import re
from pathlib import Path
from unittest.mock import patch

from . import primer_report, runtime_trial
from .interfaces import digest
from .pilot import load, restore_files
from .primer_report import check, expected, replay
from .primer_trial import jobs, manifest

# Count affected turns, not repeated diagnostics in the same traceback.
FEATURES = {
    "if": r"parse error: .*?if: control flow is not supported",
    "copy": r"ImportError: Import of 'copy' is not allowed",
    "argparse": r"ImportError: Import of 'argparse' is not allowed",
    "tempfile": r"ImportError: Import of 'tempfile' is not allowed",
    "exit": r"AttributeError: '[^']*Sys' object has no attribute 'exit'",
    "sys_import": r"ImportError: Import of 'sys' is not allowed",
    "file": r"NameError: name '__file__' is not defined",
}
OTHER = {
    "subprocess": r"ImportError: Import of 'subprocess' is not allowed",
    "testcase": r"AttributeError: Attribute 'TestCase' is not accessible",
    "sys_path": r"AttributeError: '[^']*Sys' object has no attribute 'path'",
    "pytest_import": r"ImportError: Import of 'pytest' is not allowed",
    "fixture": r"fixture\(s\) not found:",
    "invalid_json": r"unexpected keyword argument 'INVALID_JSON'",
}


def friction(trace):
    parts = [p for m in trace["messages"] for p in m["parts"]]
    output = "\n".join(
        str(p.get("content", "")) for p in parts if p["kind"] == "tool_result"
    )
    attempts = [
        p["call_id"]
        for p in parts
        if p["kind"] == "tool_call"
        and p["name"] == "terminal"
        and re.search(r"\bws-pytest\b", p["args"].get("command", ""))
    ]
    results = [
        str(p.get("content", ""))
        for p in parts
        if p["kind"] == "tool_result" and p["call_id"] in attempts
    ]
    patterns = FEATURES | OTHER
    found = [k for k, v in patterns.items() if re.search(v, output)]
    return {
        "features": found,
        "blocked": bool(set(FEATURES).intersection(found)),
        "pytest": bool(attempts),
        "test_pass": any(re.search(r"=+ \d+ passed in ", v) for v in results),
        "collection": any(
            "error during collection" in v or "errors during collection" in v
            for v in results
        ),
    }


def replay_saved(base, job):
    """Test the exact same programs under both environments, never on the host."""
    folder = base.joinpath(*job)
    tree, trace = restore_files(folder)
    case = job[1]
    app = case != "trivial" and all(
        check(replay(tree, case, i), expected(case, i)) for i in range(3)
    )
    tests = any(name.startswith("tests/") and name.endswith(".py") for name in tree)
    test_ok = False
    if tests:
        with runtime_trial.testing_workspace({}, tree) as (ws, _, _):
            result = ws.terminal("ws-pytest -q")
            test_ok = bool(result)
    return {
        "archive": digest((folder / "tree.tar").read_bytes()),
        "trace": digest((folder / "trace.json").read_bytes()),
        "program": app,
        "suite": tests,
        "suite_pass": test_ok,
        **friction(trace),
    }


def summarize(label, rows):
    print(
        label,
        len(rows),
        {
            k: sum(r[k] for r in rows)
            for k in (
                "passed",
                "completed",
                "blocked",
                "pytest",
                "test_pass",
                "collection",
                "adopted",
                "calls",
                "actions",
                "tokens",
                "program",
                "suite",
                "suite_pass",
            )
        },
        round(sum(r["usd"] for r in rows), 6),
    )
    print(
        "  friction",
        {k: sum(k in r["features"] for r in rows) for k in FEATURES | OTHER},
    )


def audit(base, plan, taught):
    if load(base / "manifest.json") != json.loads(json.dumps(plan)):
        raise ValueError(f"Study, source or SDK mismatch at {base}")
    ledger = load(base / "ledger.json")
    rows = []
    prepare = runtime_trial.prepare if taught else runtime_trial.original_prepare
    with patch.object(primer_report, "prepare", prepare):
        for job in plan["jobs"]:
            row = primer_report.audit(base, job)
            calls = [x for x in ledger if x["label"] == "/".join(job)]
            if (
                row["calls"] != len(calls)
                or abs(row["usd"] - sum(x["usd"] for x in calls)) > 1e-7
            ):
                raise ValueError(f"Cost mismatch at {job}")
            rows.append(row | replay_saved(base, job))
    if any(x["reserved"] for x in ledger) or len(ledger) != sum(
        r["calls"] for r in rows
    ):
        raise ValueError(f"Unsettled ledger at {base}")
    summarize(base.name, rows)
    for model in plan["models"]:
        summarize(model, [r for r in rows if r["model"] == model])
    return rows


def write(base, name, rows):
    (base / name).write_text("".join(json.dumps(row) + "\n" for row in rows))


def report(original, teaching, runtime=None):
    plan = runtime_trial.check_plan(original, teaching if runtime else None)
    if runtime is None:
        write(original, "runtime-baseline.jsonl", audit(original, manifest(), False))
        write(teaching, "runtime-baseline.jsonl", audit(teaching, plan, True))
        return
    write(runtime, "results.jsonl", audit(runtime, plan, True))
    for source in (original, teaching):
        rows = []
        saved = (source / "runtime-baseline.jsonl").read_text().splitlines()
        prior = {(r["model"], r["case"], r["arm"]): r for r in map(json.loads, saved)}
        for job in jobs():
            row = replay_saved(source, job)
            if any(row[k] != prior[job][k] for k in ("archive", "trace")):
                raise ValueError(f"Saved submission changed at {job}")
            rows.append({"job": "/".join(job), **row})
        write(runtime, source.name + "-replay.jsonl", rows)
        print(
            source.name,
            "on updated runtime",
            {k: sum(r[k] for r in rows) for k in ("program", "suite", "suite_pass")},
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("teaching", type=Path)
    parser.add_argument("--runtime", type=Path)
    args = parser.parse_args()
    report(args.original, args.teaching, args.runtime)
