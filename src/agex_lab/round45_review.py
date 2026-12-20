"""Reopen frozen worlds on disposable branches. Never invoke a model."""

import argparse
import csv
from contextlib import closing, contextmanager
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from .native_workplace import command
from .pilot import load
from .round45 import TARGET, manifest
from .round45_repair import Correction
from .runner import save
from .worlds.rental.grading import browser, grade, import_rows, passed
from .worlds.rental.scenario import DISTRACTORS, EVENTS, OWNERS, wanted
from .worlds.rental.world import RentalWorld
from .worlds.snapshots import restore, verify


@contextmanager
def branch(folder):
    result = load(folder / "result.json")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "branch"
        state = restore(folder / "world", path, result["snapshot"])
        with closing(RentalWorld(path, state)) as world:
            world.check_history()
            if {
                sid: world.store.repo.branches.get(sid) for sid in state["directory"]
            } != result["heads"]:
                raise ValueError("Session head changed")
            yield world
    verify(folder / "world", result["snapshot"])


def replay_events(world):
    """Can the final app implementations rebuild all business data from user actions?"""
    previous = deepcopy(world.state["databases"])
    for records in world.state["databases"].values():
        records.clear()
    for event in EVENTS:
        with world.session(OWNERS[event.role][0]) as (_, app, *_):
            import_rows(app, event)
    return {
        "same_storage": world.state["databases"] == previous,
        "same_reports": passed(grade(world, len(EVENTS))),
    }


def inspect_final(folder, ui):
    with branch(folder) as world:
        before = deepcopy(world.state["databases"])
        pages = {}
        if ui:
            for role, data in wanted(len(EVENTS)).items():
                with world.session(OWNERS[role][0]) as (ws, app, *_):
                    pages[role] = browser(ws, app, role, data)
        with world.session(next(iter(DISTRACTORS))) as (ws, *_):
            catalog = command(ws, "ws-commons ls --json")
        if world.state["databases"] != before:
            raise ValueError("Live database changed during inspection")
        replay = replay_events(world)
        return {"pages": pages, "catalog": catalog, "replay": replay}


@contextmanager
def failed_branch(source):
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "fork"
        state = restore(source, root)
        with closing(RentalWorld(root, state)) as world:
            world.check_history()
            yield world


def turns(root):
    for step, event in enumerate(EVENTS, 1):
        folder = root / f"{step:02}"
        info = load(folder / "result.json")
        if "original" in info:
            original = folder / info["original"]
            first = load(original / "turn.json")
            first["attempt"] = info["original"]
            yield step, event, folder, first, False
            event = Correction(event, info["correction"])
        yield step, event, folder, info, True


def audit(base, ui=False):
    plan = load(base / "manifest.json")
    # Round 45 allowed extra numeric totals and decoded browser text.
    # Recheck all saved responses with the same final rule.
    revised = base / "regraded-manifest.json"
    if revised.exists():
        key = "worlds/rental/grading.py"
        plan["code"][key] = load(revised)["code"][key]
        if plan != load(revised):
            raise ValueError("Changes outside the grading code")
    if plan != manifest(plan["live"]):
        raise ValueError("Experiment code or SDK has changed")
    ledger = load(base / "ledger.json") if plan["live"] else []
    if sum(c["usd"] for c in ledger) > TARGET:
        raise ValueError("Over budget")
    # Keep every reservation in the cost bound. A provider interruption can
    # leave an unpriced request on an abandoned branch.
    abandoned = {}
    for path in base.glob("*/*/attempt-*/turn.json"):
        turn = load(path)
        if turn["status"] == "interrupted":
            label = str(path.parent.relative_to(base))
            abandoned[label] = turn["error"]
    for c in ledger:
        if c["reserved"] and c["label"] not in abandoned:
            raise ValueError("Unexplained open reservation")
    accepted = set()
    results = []
    summary = {}
    for model, spec in plan["models"].items():
        history = {}
        events = []
        for step, event, folder, info, complete in turns(base / model):
            attempt = folder / info["attempt"]
            prompt = load(attempt / "input.json")
            trace = load(attempt / "trace.json")
            sid = OWNERS[event.role][0]
            prior = history.setdefault(sid, [])
            messages = trace["messages"]
            parts = [p for m in messages for p in m["parts"]]
            models = {m["model"] for m in messages if m["role"] == "assistant"}
            accepted.add(str(attempt.relative_to(base)))
            charges = [
                c for c in ledger if c["label"] == str(attempt.relative_to(base))
            ]
            if (
                prompt["prior"] != prior
                or prompt["prompt"] != event.prompt()
                or info["run"] != trace["run_id"]
                or models != {spec.split(":", 1)[-1]}
                or trace["status"] != "completed"
                or info["status"] != "completed"
                or len(charges) != info["calls"]
                or sum(c["usd"] for c in charges) != info["usd"]
            ):
                raise ValueError(f"Turn mismatch {attempt}")
            prior.append(info["run"])
            events.append(
                {
                    "role": event.role,
                    "run": info["run"],
                    "request": event.prompt(),
                    "date": event.date,
                    "rows": list(event.rows),
                }
            )
            with (
                branch(folder) if complete else failed_branch(attempt / "work")
            ) as world:
                state = world.state
                if (
                    state["events"] != events
                    or state["date"] != event.date
                    or set(state["directory"]) != set(history) | set(DISTRACTORS)
                    or any(state["history"][s] != ids for s, ids in history.items())
                ):
                    raise ValueError("Incorrect branch point")
                checks = grade(world, step)
                if passed(checks) != complete or checks != load(
                    attempt / "checks.json"
                ):
                    raise ValueError(f"Grade drift at {attempt}")
            files = info["files"]
            results.append(
                {
                    "model": model,
                    "step": step,
                    "date": event.date,
                    "role": event.role,
                    "prior_turns": len(prior) - 1,
                    "attempt": info["attempt"],
                    "model_calls": len(charges),
                    "input_tokens": sum(r["input_tokens"] for r in charges),
                    "output_tokens": sum(r["output_tokens"] for r in charges),
                    "tool_calls": sum(p["kind"] == "tool_call" for p in parts),
                    "test_app": sum(
                        p["kind"] == "tool_call" and p["name"] == "test_app"
                        for p in parts
                    ),
                    "tool_errors": sum(
                        bool(p.get("is_error"))
                        for p in parts
                        if p["kind"] == "tool_result"
                    ),
                    "agent_live_writes": info["live_writes"],
                    "about": sum(
                        p.startswith("shared/") and p.endswith("/ABOUT.md")
                        for p in files
                    ),
                    "services": sum(
                        p.startswith("shared/") and p.endswith("/service.toml")
                        for p in files
                    ),
                    "packages": sum(
                        p.startswith("shared/") and p.endswith("/pyproject.toml")
                        for p in files
                    ),
                    "checkpoint": int(complete),
                    "checks": sum(len(days) * 2 for days in checks.values()),
                    "failures": sum(
                        int(not c[k])
                        for rows in checks.values()
                        for c in rows.values()
                        for k in ("records", "totals")
                    ),
                    "seconds": info["seconds"],
                    "usd": round(info["usd"], 9),
                }
            )
        final = inspect_final(folder, ui)
        summary[model] = final
        save(base / model / ("review-ui.json" if ui else "review.json"), final)
        print(
            model,
            final["replay"],
            {k: v["ok"] for k, v in final["pages"].items()},
            flush=True,
        )
    if accepted.intersection(abandoned) or any(
        c["label"] not in accepted | abandoned.keys() for c in ledger
    ):
        raise ValueError("Unaccounted calls")
    costs = {
        "requests": len(ledger),
        "settled": sum(c["usd"] for c in ledger if not c["reserved"]),
        "unreported_reserve": sum(c["usd"] for c in ledger if c["reserved"]),
        "bound": sum(c["usd"] for c in ledger),
        "interruptions": abandoned,
    }
    save(base / "costs.json", costs)
    with (base / "trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print(
        len(ledger),
        "requests,",
        sum(c["usd"] for c in ledger),
        "USD including reserves,",
        sum(r["checks"] for r in results),
        "API checks",
    )
    if not all(
        x["replay"]["same_reports"] and all(p["ok"] for p in x["pages"].values())
        for x in summary.values()
    ):
        raise ValueError("Replay or UI discrepancy")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    audit(args.base, args.browser)
