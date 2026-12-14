"""Offline scoring of repaired, regressed and unchanged Round 16 workspaces."""

import argparse
import json
import random
import re
import tomllib
from pathlib import Path

from . import advertising, advertising_trial, upstream_trial
from .advertising_report import replay
from .cedar import check
from .commons import protocol
from .connected import workspace
from .discovery import revision
from .evolution_report import subtree
from .interfaces import freeze
from .pilot import load, restore_files
from .reuse import slots
from .upstream import FOLDER, PACKAGE, fix, jobs, setup


def stress():
    """Additional unseen calendars. Keep the notice's concrete example separate."""
    rng = random.Random(1616)
    teams = []
    for _ in range(40):
        t = rng.randrange(10, 40)
        teams.append(
            {
                "busy": [[t, t + 20], [t + 24, t + 30]],
                "series": [
                    {
                        "first": t - 5,
                        "duration": 4,
                        "period": 10,
                        "count": 4,
                        "skip": [1],
                        "move": {"1": t, "2": t + 9},
                        "before": 1,
                        "after": 2,
                    }
                ],
                "openings": [
                    [t - 1, t + 8],
                    [t + 5, t + rng.randrange(12, 24)],
                    [t + 25, t + 29],
                ],
                "starts": rng.sample(range(t - 10, t + 35), 22),
                "length": rng.randrange(1, 9),
            }
        )
    answers = [[len(valid), min(valid, default=None)] for valid in map(slots, teams)]
    return json.dumps({"teams": teams}).encode(), answers


def extra(tree):
    body, expected = stress()
    files = {k: v for k, v in tree.items() if k != "answer.json"}
    files["input.json"] = body
    with workspace({}, files) as (ws, _, _):
        return bool(
            ws.terminal("python app.py")
            and ws.files.exists("input.json")
            and ws.files.get("input.json") == body
            and ws.files.exists("answer.json")
            and check(ws.files.get("answer.json"), expected)
        )


def correctness(tree):
    body, answers = advertising.fixture("calendar", 0)
    shown = tree.get("input.json") == body and check(
        tree.get("answer.json", b""), answers
    )
    batches = [replay("calendar", tree, i) for i in range(3)]
    new = extra(tree)
    return {
        "shown": shown,
        "replay": batches,
        "extra": new,
        "passed": shown and all(batches) and new,
    }


def binding(files, spec, meta):
    """Do not credit changes to the lockfile alone as adoption."""
    before = subtree(spec["peers"][spec["sid"]][0], FOLDER)
    after = subtree(fix(spec["peers"][spec["sid"]][0]), FOLDER)
    if (
        meta["revision"] != revision(after)
        or meta["session"] != spec["sid"]
        or meta["path"] != FOLDER
    ):
        raise ValueError("Unexpected advertised revision")
    try:
        pins = tomllib.loads(files.get("ws-libs.toml", b"").decode()).get(
            "libraries", {}
        )
        for name, pin in pins.items():
            if pin["source"] != spec["sid"] + ":" + FOLDER:
                continue
            local = subtree(files, "vendor/" + name)
            if (
                local == after
                and pin["revision"] == revision(after)
                and pin["commit"] == meta["commit"]
            ):
                return "updated", name
            if local == before and pin["revision"] == revision(before):
                return "old", name
            return "modified", name
    except (ValueError, KeyError, AttributeError, TypeError):
        return "invalid", None
    return "none", None


def score(spec, tree, trace, meta):
    original = spec["files"]
    changes = sorted(
        k for k in original.keys() | tree.keys() if original.get(k) != tree.get(k)
    )
    calls = [
        p for m in trace["messages"] for p in m["parts"] if p["kind"] == "tool_call"
    ]
    commands = "\n".join(p["args"].get("command", "") for p in calls)
    state, alias = binding(tree, spec, meta)
    dep = None
    if alias:
        prefix = f"vendor/{alias}/"
        stripped = {k: v for k, v in tree.items() if not k.startswith(prefix)}
        dep = replay("calendar", tree, 0) and not replay("calendar", stripped, 0)
    return {
        **correctness(tree),
        "binding": state,
        "depends": dep,
        "changed": changes,
        "app_changed": "app.py" in changes,
        "input_changed": "input.json" in changes,
        "copy_changed": PACKAGE + ".py" in changes,
        "checked": bool(re.search(r"\bws-lib\s+outdated\b", commands)),
        "update_command": bool(re.search(r"\bws-lib\s+update\b", commands)),
        "upstream_lookup": bool(
            re.search(r"ws-commons|/commons/|ws-git\s+show", commands)
        ),
    }


def audit(source, base):
    freeze(base / "manifest.json", upstream_trial.manifest(source))
    for stage in advertising_trial.STAGES:
        advertising_trial.verify(source, stage)
    upstream_trial.verify(source, base)
    ledger = load(base / "ledger.json")
    rows = []
    initial = {}
    for job in jobs():
        model, group, origin, arm = job
        key = "/".join(job)
        folder = base / key
        spec = setup(source, job)
        if job[:-1] not in initial:
            initial[job[:-1]] = correctness(spec["files"])
        r = load(folder / "result.json")
        tree, trace = restore_files(folder)
        outcome = score(spec, tree, trace, r["upstream"])
        calls = [c for c in ledger if c["label"] == key]
        row = {
            "model": model,
            "group": group,
            "origin": origin,
            "arm": arm,
            "before": initial[job[:-1]],
            **outcome,
            **{k: r[k] for k in ("status", "actions", "requests", "elapsed", "usd")},
            **{k: sum(c[k] for c in calls) for k in ("input_tokens", "output_tokens")},
        }
        rows.append(row)
        print(key, row["passed"], row["binding"], row["changed"], flush=True)
    freeze(base / "grading.json", protocol(["upstream_report"]))
    freeze(base / "summary.json", rows)
    print(len(rows), "turns", len(ledger), "calls", sum(r["usd"] for r in rows), "USD")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    audit(args.source.resolve(), args.output.resolve())
