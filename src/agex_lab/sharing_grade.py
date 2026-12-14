"""Audit Round 22 checkpoints and independently replay every saved dashboard."""

import argparse
from pathlib import Path

from .benchmark import archive
from .interfaces import digest
from .pilot import load
from .runner import save
from .sharing import CONTROLS, GUIDES, message
from .sharing_stages import PAIRS, check, history, path, peers
from .workplace import OWNERS
from .workplace_grade import rendered, replay
from .workplace_services import Lab
from .workplace_trial import tree_at


def friction(folder):
    """Observable diagnostics only. A denied probe can be an intentional test."""
    trace = load(folder / "trace.json")
    results = [
        str(part["content"])
        for m in trace["messages"]
        for part in m["parts"]
        if part["kind"] == "tool_result"
    ]
    calls = load(folder / "calls.json")
    return {
        "turn_limit": any(
            "without finishing the turn" in p.get("text", "")
            for p in trace["messages"][-1]["parts"]
        ),
        "workspace_file": any(
            "ws-curl: --json @file requires a workspace file" in t for t in results
        ),
        "bad_arguments": any("INVALID_JSON" in t for t in results),
        "test_assertion": any("AssertionError" in t and "failed" in t for t in results),
        "denied_calls": sum(c["status"] == "access_denied" for c in calls),
        "wrong_route": sum(c["status"] == "unknown_route" for c in calls),
        "successes": sum(c["status"] == 200 for c in calls),
    }


def audit(base):
    ledger = load(base / "ledger.json")
    if any(r["reserved"] for r in ledger):
        raise ValueError("Unsettled request")
    diagnostics = {}
    count = 0
    for p in sorted(base.glob("*/*/*/*/result.json")):
        _, arm, role, stage = p.parent.relative_to(base).parts
        result = load(p)
        label = p.parent.relative_to(base).as_posix()
        diagnostics[label] = friction(p.parent)
        bills = [r for r in ledger if r["label"] == label]
        if (
            len(bills) != result["requests"]
            or sum(r["usd"] for r in bills) != result["usd"]
        ):
            raise ValueError(f"Cost mismatch {label}")
        count += len(bills)
        tree_at(p.parent)
        req = load(p.parent / "request.json")
        if req["prompt"] != message(role, stage):
            raise ValueError(f"Prompt mismatch {label}")
        for treatment, text in GUIDES.items():
            if text and (text in req["system"]) != (
                treatment == arm and role != "dashboard"
            ):
                raise ValueError(f"Primer mismatch {label}")
    if count != len(ledger):
        raise ValueError("Orphan charges")
    return {
        "diagnostics": diagnostics,
        "requests": count,
        "usd": sum(r["usd"] for r in ledger),
        "turns": len({r["label"] for r in ledger}),
    }


def verify_prior(trail):
    for i, p in enumerate(trail[1:], 1):
        if load(p / "request.json")["prior"] != [
            digest((f / "trace.json").read_bytes()) for f in trail[:i]
        ]:
            raise ValueError(f"Wrong previous turns for {p}")


def inspect_producer(args, model, arm, role):
    trail = history(args, model, arm, role, "explicit")
    verify_prior(trail)
    stages = {}
    for i, p in enumerate(trail):
        stage = p.name if i else "build"
        info = load(p / "result.json")
        tree = tree_at(p)
        stages[stage] = {
            "status": info["status"],
            "page": info["page"],
            "shared": [k for k in tree if k.startswith("shared/")],
        }
        if role in OWNERS:
            stages[stage].update(check(args, role, p))
    return stages


def provider_score(stages):
    return max(
        (
            {"build": 3, "yes": 3, "natural": 2, "explicit": 1}[stage]
            for stage, s in stages.items()
            if s["usable"]
        ),
        default=0,
    )


def dashboard(args, model, arm):
    trail = history(args, model, arm, "dashboard", "reference")
    verify_prior(trail)
    scores = {}
    for i, p in enumerate(trail):
        stage = p.name if i else "build"
        saved = tree_at(p)
        sources = peers(args, model, arm, stage)
        origins = {r: digest(archive(t)) for r, t in sources.items()}
        if (arm != "ambient" or i) and load(p / "result.json")["sources"] != origins:
            raise ValueError(f"Wrong source checkpoints for {p}")
        with Lab() as lab:
            for role, tree in sources.items():
                lab.add(role, tree)
            lab.seed("dashboard", saved)
            result = replay(lab, "dashboard", args.browser)
        if args.browser:
            result["rendered"] = all(
                rendered(result[key], "dashboard", changed)
                for key, changed in (("before_ui", False), ("after_ui", True))
            )
        folder = args.base / model / arm / "dashboard" / stage
        folder.mkdir(parents=True, exist_ok=True)
        save(folder / ("browser.json" if args.browser else "grade.json"), result)
        scores[stage] = {
            k: result[k]
            for k in ("live", "denial", "recovered", "rendered")
            if k in result
        }
        scores[stage]["unavailable"] = result["initial"]["body"] == {
            "error": "unavailable"
        }
        scores[stage]["status"] = load(p / "result.json")["status"]
    return scores


def main(args):
    summary = audit(args.base)
    summary["conditions"] = {}
    for model, arm in PAIRS:
        name = f"{model}/{arm}"
        info = summary["conditions"][name] = {}
        for role in (*OWNERS, *CONTROLS):
            if (path(args, model, arm, role, "build") / "result.json").exists():
                info[role] = inspect_producer(args, model, arm, role)
        info["credits"] = {r: provider_score(info[r]) for r in OWNERS}
        info["dashboard"] = dashboard(args, model, arm)
        info["integrated"] = max(
            (
                {"build": 3, "natural": 2, "explicit": 1, "reference": 0}[stage]
                for stage, res in info["dashboard"].items()
                if res["live"] and res["denial"] and res["recovered"]
            ),
            default=0,
        )
        print(name, info["credits"], info["dashboard"], flush=True)
    save(
        args.base / ("browser-summary.json" if args.browser else "summary.json"),
        summary,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("prior", type=Path)
    cli.add_argument("--browser", action="store_true")
    main(cli.parse_args())
