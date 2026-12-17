"""Validate matched requests, rescore offline in clean stores and emit aggregate rows."""

import argparse
import csv
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from .benchmark import ROOT
from .commons import protocol
from .ergonomics import sdk
from .library_options import seed_files
from .pilot import load
from .rental import PARTICIPANTS, timeline
from .rental_workspace import TEAM, Business
from .round44 import CALLS, CREDITS, LAYOUTS, MODELS44, TARGET
from .workplace_trial import tree_at


def replay(layout, trees, latest, credit):
    """Only the most recent project subtree propagates. Other files stay local."""
    with TemporaryDirectory() as tmp, closing(Business(tmp, layout)) as world:
        for role, tree in trees.items():
            with world.store.open(PARTICIPANTS[role], root=ROOT) as ws:
                seed_files(ws, tree)
                ws.commit()
            world.active.append(role)
        if world.shared:
            with world.store.open(TEAM, root=ROOT) as team:
                team.take(world.pin(PARTICIPANTS[latest]), "project")
        return world.grade(credit)


def review(base):
    manifest = load(base / "manifest.json")
    live = manifest["live"]
    jobs = [
        [m, w, c]
        for c in (CREDITS if live else CREDITS[:1])
        for m in (MODELS44 if live else ["scripted"])
        for w in LAYOUTS
    ]
    if (
        manifest["jobs"] != jobs
        or manifest["curator"]
        or manifest["code"] != protocol(manifest["code"])
        or manifest["sdk"] != sdk()
        or manifest["agex"] != version("agex")
        or manifest["models"] != MODELS44
        or manifest["target"] != TARGET
        or manifest["max_calls"] != CALLS
    ):
        raise ValueError("Changed experiment")
    ledger = load(base / "ledger.json") if live else []
    if any(c["reserved"] for c in ledger) or sum(c["usd"] for c in ledger) > TARGET:
        raise ValueError("Unsettled or over budget")
    rows = []
    for model, layout, credit in jobs:
        trees = {}
        history = {}
        for step, task in enumerate(timeline(credit), 1):
            folder = base / model / layout / str(credit) / str(step)
            label = str(folder.relative_to(base))
            info = load(folder / "input.json")
            result = load(folder / "result.json")
            trace = load(folder / "trace.json")
            calls = [c for c in ledger if c["label"] == label]
            prior = history.setdefault(task.role, [])
            messages = trace["messages"]
            models = {m["model"] for m in messages if m["role"] == "assistant"}
            wanted = MODELS44[model].split(":", 1)[1] if live else "scripted"
            notices = [
                p
                for m in messages
                if m["role"] == "user"
                for p in m["parts"]
                if "[event from ws-lib " in p.get("text", "")
            ]
            commands = [
                p["args"]["command"]
                for m in messages
                if m["role"] == "assistant"
                for p in m["parts"]
                if p["kind"] == "tool_call"
                and p["name"] == "terminal"
                and isinstance(p.get("args"), dict)
                and "command" in p["args"]
            ]
            if (
                models != {wanted}
                or info["prior"] != prior
                or info["prompt"] != task.prompt
                or result["role"] != task.role
                or trace["status"] != "completed"
                or result["status"] != "completed"
                or len(calls) != result["calls"]
                or sum(c["usd"] for c in calls) != result["usd"]
            ):
                raise ValueError(f"Unmatched turn {label}")
            prior.append(trace["run_id"])
            trees[task.role] = tree_at(folder)
            checks = replay(layout, trees, task.role, task.credit)
            recorded = load(folder / "checks.json")
            scores = {
                r: all(c["ok"] for c in cases.values()) for r, cases in checks.items()
            }
            if scores != result["pass"] or checks != recorded:
                raise ValueError(f"Replay diverged at {label}")
            results = [
                p
                for m in trace["messages"]
                for p in m["parts"]
                if p["kind"] == "tool_result"
            ]
            reads = checks.get("dashboard", {}).get("changed", {}).get("reads", [])
            rows.append(
                {
                    "model": model,
                    "layout": layout,
                    "break_credit": credit,
                    "step": step,
                    "role": task.role,
                    "passed": sum(
                        c["ok"] for cases in checks.values() for c in cases.values()
                    ),
                    "checks": sum(map(len, checks.values())),
                    "dashboard": int(scores["dashboard"])
                    if "dashboard" in scores
                    else "",
                    "staffing_db": int(PARTICIPANTS["staffing"] in reads)
                    if reads
                    else "",
                    "inventory_db": int(PARTICIPANTS["inventory"] in reads)
                    if reads
                    else "",
                    "library_notices": len(notices),
                    "update_command": int(
                        any("ws-lib update " in cmd for cmd in commands)
                    ),
                    "peer_module_edits": sum(
                        f"project/{r}.py" in result["changed"]
                        for r in PARTICIPANTS
                        if r != task.role
                    ),
                    "model_calls": len(calls),
                    "tools": len(results),
                    "errors": sum(p["is_error"] for p in results),
                    "input_tokens": sum(c["input_tokens"] for c in calls),
                    "output_tokens": sum(c["output_tokens"] for c in calls),
                    "seconds": result["seconds"],
                    "usd": round(result["usd"], 9),
                }
            )
    if sum(r["model_calls"] for r in rows) != len(ledger):
        raise ValueError("Unaccounted charges")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    rows = review(args.base)
    with (args.base / "trials.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(
        len(rows),
        "turns,",
        sum(r["passed"] for r in rows),
        "/",
        sum(r["checks"] for r in rows),
        "checks,",
        sum(r["usd"] for r in rows),
        "USD",
    )


if __name__ == "__main__":
    main()
