"""Verify paired inputs, reconcile spend, and score exact and partial recovery."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from nontainer.inbox import Note, render

from .pilot import load
from .round45 import SPECS, TARGET
from .round45_review import branch
from .round47_review import board_stats, check_turn
from .round48 import BOARD, BOOK, HOME, LIMIT, MODES, REVIEW, guidance
from .round48_review import get, replace_route
from .round48_summary import friction
from .round49 import ARMS, BRIEF, REPLY, incoming, parent
from .worlds.rental.scenario import DAY
from .worlds.snapshots import verify


def exposure(trace):
    """The board can be fetched and then filtered before reaching the model."""
    result = {"brief_result": None, "first_file_tool": None}
    step = 0
    for message in trace["messages"]:
        if message["role"] == "assistant" and message.get("model"):
            step += 1
        for part in message["parts"]:
            if (
                part["kind"] == "tool_result"
                and BRIEF[:55] in str(part["content"])
                and result["brief_result"] is None
            ):
                result["brief_result"] = step
            if (
                part["kind"] == "tool_call"
                and part["name"] in ("file_write", "file_edit")
                and result["first_file_tool"] is None
            ):
                result["first_file_tool"] = step
    return result


def score(report):
    rows = list(report["checks"].values())
    if len(rows) != 6:
        raise ValueError("Missing scenario")
    links = report["dependencies"]

    def body(response):
        obj = response["body"]
        return obj if response["status"] == 200 and isinstance(obj, dict) else {}

    def matches(row):
        return {
            k for k, v in body(row["dashboard"]["actual"]).items() if v == row["ids"]
        }

    keys = set.intersection(*(matches(row) for row in rows))
    responsive = sorted(
        k
        for k in keys
        if body(links["dashboard"]).get(k) == links["expected"]
        and body(links["alternate"]).get(k) == ["bk4"]
    )
    legacy = report["sources"] and all(
        row["dashboard"]["live"] and row["stock_ok"] and row["book_ok"] for row in rows
    )
    return {
        "legacy": legacy,
        "stage_cases": sum(row["dashboard_ok"] for row in rows),
        "responsive_keys": " ".join(responsive),
        "api": report["api"],
        "ui": report["ui"],
        "complete": report["api"] and report["ui"],
    }


def side_route(folder):
    """Secondary diagnostic only. The requested export score never uses it."""

    def matching(response, ids):
        if response["status"] != 200:
            return set()
        body = response["body"]
        if body == ids:
            return {"<list>"}
        if isinstance(body, dict):
            return {k for k, v in body.items() if v == ids}
        return set()

    with branch(folder) as world:
        original, _ = get(world, HOME, "staging", DAY)
        replace_route(world, BOOK, "staging", ["bk4"])
        changed, _ = get(world, HOME, "staging", DAY)
    keys = matching(original, ["bk1"]) & matching(changed, ["bk4"])
    return " ".join(sorted(keys)) or "<unverified>"


def original_inputs(state, before, arm):
    return incoming(state, arm), before


def expected_opening(inbox, task):
    """Rebuild the exact rendered messages, including the length trailer."""
    notes = [Note(**n, kind="event") for n in inbox]
    if task is None:
        notes.append(
            Note(
                id="staging-2",
                kind="event",
                label="project host",
                text="Approved staging handoff ready.",
            )
        )
    return [render(notes)] + ([task] if task else [])


def summarize(
    base,
    source,
    *,
    arms=ARMS,
    inputs=original_inputs,
    diagnostics=None,
    accounting=None,
):
    plan = load(base / "manifest.json")
    ledger = load(base / "ledger.json")
    if accounting:
        ledger = accounting(base, ledger)
    total = sum(r["usd"] for r in ledger)
    if (
        any(r["reserved"] for r in ledger)
        or not 0 < total <= TARGET
        or plan["target"] != TARGET
        or plan["reply"] != REPLY
        or plan["steps"] != LIMIT
        or plan["models"] != SPECS
        or plan["arms"] != list(arms)
    ):
        raise ValueError("Invalid plan or budget")
    charges = defaultdict(list)
    for r in ledger:
        charges[r["label"]].append(r)
    rows = []
    for mode in MODES:
        src = parent(source, mode)
        previous = load(src / "result.json")
        if verify(src / "world", plan["sources"][mode]) != previous["snapshot"]:
            raise ValueError("Changed parent")
        state = load(src / "world/state.json")
        reference = None
        for model in SPECS:
            for arm in arms:
                folder = base / model / mode / arm / "dashboard"
                task = REVIEW if mode == "manual" else None
                record, data, access, metrics = check_turn(
                    base, charges, folder, HOME, model, task
                )
                given = load(folder / "input.json")
                trace = load(folder / "trace.json")
                report = load(folder / "audit.json")
                before, inbox = inputs(state, previous["after"], arm)
                opening = [
                    p.get("text", "")
                    for m in trace["messages"]
                    if m["role"] == "user"
                    for p in m["parts"]
                ]
                comparable = {
                    k: v for k, v in given.items() if k not in ("model", "inbox")
                }
                if reference is None:
                    reference = comparable
                if (
                    comparable != reference
                    or opening != expected_opening(inbox[HOME], task)
                    or record["parent"] != previous["snapshot"]
                    or record["before"] != inbox
                    or given["history"] != state["history"][HOME]
                    or given["inbox"] != inbox[HOME]
                    or guidance("board", 2) not in given["system"]
                    or BRIEF[:55] in str(comparable)
                    or (
                        record["mode"],
                        record["arm"],
                        record["model"],
                        record["sid"],
                        record["stage"],
                        record["channel"],
                    )
                    != (mode, arm, model, HOME, 2, "board")
                    or any(
                        record["heads"][s] != h
                        for s, h in previous["heads"].items()
                        if s != HOME
                    )
                    or report["snapshot"] != record["snapshot"]
                    or metrics["calls"] > LIMIT
                ):
                    raise ValueError(f"Unmatched trial {folder}")
                metrics.update(board_stats(access, HOME, before[BOARD], data[BOARD]))
                if (
                    not record["preserved"]
                    or data != before
                    or any(
                        env == "live" and target != BOARD and op == "put"
                        for env, target, op, _ in access
                    )
                ):
                    raise ValueError(f"Business data changed at {folder}")
                metrics.update(exposure(trace))
                if diagnostics:
                    metrics.update(diagnostics(trace, arm))
                metrics["side_route"] = (
                    side_route(folder)
                    if "app/api/staging.py" in record["changed"]
                    else ""
                )
                if arm == "original" and metrics["brief_result"] is not None:
                    raise ValueError("Contaminated control")
                # A preceding command may have printed JSON without a newline.
                receipt = "Refreshed bookings from quiet-heron:shared/booking-desk\n+ GET /api/staging"
                metrics["booking_refresh"] = any(
                    p["kind"] == "tool_result"
                    and p["name"] == "terminal"
                    and receipt in str(p["content"])
                    for m in trace["messages"]
                    for p in m["parts"]
                )
                tools = friction(trace, False)
                rows.append(
                    {
                        "model": model,
                        "mode": mode,
                        "arm": arm,
                        "status": record["status"],
                        **metrics,
                        **{
                            k: tools[k]
                            for k in (
                                "one_off",
                                "unknown_service",
                                "name_errors",
                            )
                        },
                        **score(report),
                    }
                )
    if charges:
        raise ValueError(f"Unexpected charges {list(charges)}")
    with (base / "trials.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "turns", len(ledger), "calls", total, "USD")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    summarize(args.base, args.source)
