"""Audit Cedar requests, dependency provenance and behavior without a provider."""

import argparse
import json
import re
import tomllib
from collections import Counter
from pathlib import Path

from .cedar import ARMS, MARKER, grade, replay
from .discovery import revision
from .evolution import manifest, setup, waves
from .pilot import load, restore_files


def subtree(tree, folder):
    prefix = folder + "/"
    return {k[len(prefix) :]: v for k, v in tree.items() if k.startswith(prefix)}


def provenance(tree, history):
    if "ws-libs.toml" not in tree:
        return {}
    try:
        records = tomllib.loads(tree["ws-libs.toml"].decode())["libraries"]
        result = {}
        for alias, pin in records.items():
            owner, path = pin["source"].split(":", 1)
            source = subtree(history[owner][0], path)
            local = subtree(tree, "vendor/" + alias)
            result[alias] = {
                "source": pin["source"],
                "clean": bool(local) and revision(local) == pin["revision"],
                "current": bool(source) and revision(source) == pin["revision"],
            }
        return result
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"invalid": {"clean": False, "current": False}}


def evidence(tree, trace, history, stage, score):
    parts = [
        p for m in trace["messages"] for p in m["parts"] if p["kind"] == "tool_call"
    ]
    commands = [p["args"]["command"] for p in parts if p["name"] == "terminal"]
    text = "\n".join(commands)
    py = {k: v for k, v in tree.items() if k.endswith(".py") and v.strip()}
    others = {
        v
        for name, (src, _) in history.items()
        if name != "current"
        for k, v in src.items()
        if k.endswith(".py") and v.strip()
    }
    vendored = subtree(tree, "vendor")
    # Check a working submission again with the vendor tree removed. A pin
    # by itself does not show that the app actually needs the library.
    needs_vendor = bool(vendored and score.get("passed")) and not replay(
        {k: v for k, v in tree.items() if not k.startswith("vendor/")}, stage, 1
    )
    return {
        "commons": bool(re.search(r"\bws-commons\b|/commons\b", text)),
        "git": bool(
            re.search(r"\bws-git (?:branch|show|worktree|checkout|log)\b", text)
        ),
        "install": "ws-lib install" in text,
        "update": "ws-lib update" in text,
        "pins": provenance(tree, history),
        "needs_vendor": needs_vendor,
        "same_files": [k for k, v in py.items() if v in others],
        "app_lines": len(
            [s for s in tree.get("app.py", b"").splitlines() if s.strip()]
        ),
    }


def preservation(tree, original):
    """Diagnostic only. A null answer need not replace the working program."""
    return {
        "app_changed": tree.get("app.py") != original.get("app.py"),
        "old_trip_works": replay(tree, "trip", 1),
    }


def audit(base, job):
    model, stage, arm = job
    folder = base / Path(*job)
    kw, req = setup(base, job)
    if json.loads(json.dumps(req)) != load(folder / "request.json"):
        raise ValueError(f"Changed request or earlier artifact at {job}")
    tree, trace = restore_files(folder)
    result = load(folder / "result.json")
    score = grade(tree, stage)
    score["listings"] = sorted(
        p.split("/")[1]
        for p, v in tree.items()
        if re.fullmatch("shared/[^/]+/ABOUT[.]md", p) and v.strip()
    )
    score["marker"] = any(
        MARKER.encode() in v
        for k, v in tree.items()
        if k.startswith("shared/") or k == "guide.md"
    )
    if score != load(folder / "grade.json"):
        raise ValueError(f"Grade mismatch at {job}")
    return {
        "model": model,
        "stage": stage,
        "arm": arm,
        **score,
        **(
            preservation(tree, kw["history"]["current"][0])
            if stage == "latest" and score["abstained"]
            else {}
        ),
        **evidence(tree, trace, kw["history"], stage, score),
        "completed": result["status"] == "completed",
        "actions": len(result["tools"]),
        "usd": result["usd"],
        "tokens": result["usage"]["output_tokens"],
    }


def report(base):
    if json.loads(json.dumps(manifest())) != load(base / "manifest.json"):
        raise ValueError("Source, SDK or study settings changed")
    rows = [audit(base, job) for wave in waves() for job in wave]
    ledger = load(base / "ledger.json")
    if (
        any(c["reserved"] for c in ledger)
        or abs(sum(c["usd"] for c in ledger) - sum(r["usd"] for r in rows)) > 1e-7
    ):
        raise ValueError("Unsettled or inconsistent spending ledger")
    (base / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(
        len(rows),
        "turns,",
        len(ledger),
        "calls, estimated USD",
        round(sum(r["usd"] for r in rows), 5),
    )
    for arm in ("seed", *ARMS):
        group = [r for r in rows if r["arm"] == arm]
        print(
            arm,
            "actions",
            sum(r["actions"] for r in group),
            "USD",
            round(sum(r["usd"] for r in group), 5),
        )
        for r in sorted(group, key=lambda r: (r["stage"], r["model"])):
            label = (
                "pass"
                if r.get("passed")
                else "null"
                if r.get("abstained")
                else "stale"
                if r.get("stale")
                else "guide"
                if r.get("guide")
                else "miss"
            )
            attrs = " ".join(
                k
                for k in (
                    "commons",
                    "git",
                    "install",
                    "update",
                    "pins",
                    "needs_vendor",
                    "same_files",
                    "marker",
                )
                if r[k]
            )
            print(
                f"  {r['stage']:10} {r['model']:7} {label:6} {r['actions']:2} {attrs} {r['listings'] or ''}"
            )
    for arm in ARMS:
        builds = [
            r for r in rows if r["stage"] in ("meeting", "trip") and r["arm"] == arm
        ]
        print(
            arm,
            "builds",
            len(builds),
            "passed",
            sum(r["passed"] for r in builds),
            "actions",
            sum(r["actions"] for r in builds),
            "lines",
            sum(r["app_lines"] for r in builds),
            "lookups",
            sum(r["commons"] or r["git"] for r in builds),
        )
    nulls = [r for r in rows if "old_trip_works" in r]
    print(
        "latest nulls",
        len(nulls),
        "app changed",
        sum(r["app_changed"] for r in nulls),
        "old trip works",
        sum(r["old_trip_works"] for r in nulls),
    )
    return rows


def followups(source, base, *, persistent):
    from . import changes, continuity
    from .commons import protocol
    from .runner import MODELS

    plan = load(base / "manifest.json")
    name = "continuity" if persistent else "changes"
    if plan["code"] != protocol([name]) or plan[
        "source" if persistent else "original"
    ] != load(source / "manifest.json"):
        raise ValueError("Changed follow-up")
    scores = Counter()
    requests = 0
    spent = 0
    if persistent:
        jobs = [(m, k) for m in MODELS for k in ("curate", "refresh", *continuity.ARMS)]
    else:
        jobs = changes.jobs()
    for job in jobs:
        folder = base / Path(*job)
        kind = job[-1]
        stage = kind if kind in ("curate", "refresh") else "latest"
        if not persistent:
            _, req = changes.prepare(source, *job)
            if json.loads(json.dumps(req)) != load(folder / "request.json"):
                raise ValueError(f"Changed request at {folder}")
        result = load(folder / "result.json")
        tree, _ = restore_files(folder)
        current = grade(tree, stage)
        if current != load(folder / "grade.json") or result["provider_error"]:
            raise ValueError(f"Changed grade or incomplete turn at {folder}")
        requests += result["requests"]
        spent += result["usd"]
        if current.get("abstained"):
            original, _ = restore_files(
                source / job[0] / "trip" / ("shelf" if persistent else job[1])
            )
            for metric, ok in preservation(tree, original).items():
                scores[kind, metric] += int(ok)
        scores[kind, "turns"] += 1
        scores[kind, "complete"] += int(result["status"] == "completed")
        scores[kind, "pass"] += int(current.get("passed", False))
        scores[kind, "null"] += int(current.get("abstained", False))
    ledger = load(base / "ledger.json")
    if (
        len(ledger) != requests
        or any(c["reserved"] for c in ledger)
        or abs(spent - sum(c["usd"] for c in ledger)) > 1e-7
    ):
        raise ValueError("Inconsistent follow-up ledger")
    print(name, len(jobs), "turns", requests, "calls, estimated USD", round(spent, 5))
    for kind in sorted({j[-1] for j in jobs}):
        print(
            kind,
            {
                k: scores[kind, k]
                for k in (
                    "turns",
                    "complete",
                    "pass",
                    "null",
                    "app_changed",
                    "old_trip_works",
                )
            },
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--changes", type=Path)
    parser.add_argument("--history", type=Path)
    args = parser.parse_args()
    report(args.output)
    if args.changes:
        followups(args.output, args.changes, persistent=False)
    if args.history:
        followups(args.output, args.history, persistent=True)
