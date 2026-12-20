"""Reconcile Round 48 transitions, real wake openings and the single charge ledger."""

import argparse
import csv
import re
from collections import defaultdict
from copy import deepcopy
from pathlib import Path

from .pilot import load
from .round45 import SPECS, TARGET
from .round47_review import board_stats, check_turn
from .round48 import (
    BOARD,
    CHANNELS,
    LIMIT,
    MODES,
    REVIEW,
    TASK,
    TEAM,
    guidance,
    triggers,
)
from .round48b import NAMES, pairs, renamed
from .worlds.snapshots import verify


def friction(trace, alternate):
    parts = [part for m in trace["messages"] for part in m["parts"]]
    tools = [p for p in parts if p["kind"] == "tool_call"]
    commands = [
        p["args"].get("command", "")
        for p in tools
        if p["name"] == "terminal" and isinstance(p["args"], dict)
    ]
    # Count positive acknowledgments, not refresh advice in a handoff.
    results = [
        str(p["content"])
        for p in parts
        if p["kind"] == "tool_result" and p["name"] == "terminal"
    ]
    # Syntactic attempts only. A single shell call can contain several probes.
    direct = re.compile(
        r"(?:^|[;&|])\s*ws-service call \S+ (?:GET|POST|PUT|PATCH|DELETE)\s",
        re.MULTILINE,
    )
    invalid = [
        p["name"]
        for p in parts
        if p["kind"] == "tool_result"
        and p["is_error"]
        and str(p["content"]).startswith("there is no tool named ")
    ]
    offered = NAMES.values() if alternate else NAMES.keys()
    return {
        "naming": "verb-first" if alternate else "original",
        "file_calls": sum(p["name"] in offered for p in tools),
        "unknown_names": " ".join(invalid),
        "name_errors": len(invalid),
        "inverted": sum(
            n in (NAMES.keys() if alternate else NAMES.values()) for n in invalid
        ),
        "refresh": sum(
            bool(re.search(r"^Refreshed \S+ from ", t, re.MULTILINE)) for t in results
        ),
        "one_off": sum(len(direct.findall(c)) for c in commands),
        "unknown_service": sum(t.count("Unknown Commons service.") for t in results),
    }


def summarize(base, source):
    plan = load(base / "manifest.json")
    ledger = load(base / "ledger.json")
    cost = sum(c["usd"] for c in ledger)
    if cost > TARGET or any(c["reserved"] for c in ledger) or plan["steps"] != LIMIT:
        raise ValueError("Check ledger or budget")
    charges = defaultdict(list)
    for row in ledger:
        charges[row["label"]].append(row)
    paired = (base / "names.json").exists()
    rows = []

    def verify_step(folder, prev, model, channel, stage, mode):
        sid = TEAM[stage]
        task = TASK if stage == 0 else REVIEW if mode == "manual" else None
        result, data, access, metrics = check_turn(
            base, charges, folder, sid, model, task
        )
        given = load(folder / "input.json")
        parent = load(prev / "result.json")
        trace = load(folder / "trace.json")
        opening = " ".join(
            p.get("text", "")
            for m in trace["messages"]
            if m["role"] == "user"
            for p in m["parts"]
        )
        active = "Approved staging handoff ready." in opening
        if (
            result["parent"] != parent["snapshot"]
            or result["mode"] != mode
            or result["sid"] != sid
            or result["stage"] != stage
            or result["channel"] != channel
            or result["trigger"] != triggers(result["before"], result["after"], stage)
            or active != (mode == "wake")
            or given["inbox"] != result["before"][sid]
            or guidance(channel, stage) not in given["system"]
            or any(
                parent["heads"][s] != result["heads"][s]
                for s in parent["heads"]
                if s != sid
            )
            or stage
            and (not parent["trigger"] or result["before"] != parent["after"])
        ):
            raise ValueError(f"Handoff mismatch at {folder}")
        if (metrics["calls"] > 40) != (folder / "at40.json").exists() or metrics[
            "calls"
        ] > LIMIT:
            raise ValueError("Missing or inconsistent checkpoint")
        original = load(prev / "world/state.json")["databases"]
        board = board_stats(access, sid, deepcopy(original[BOARD]), data[BOARD])
        notes = [
            n
            for batch in result["after"].values()
            for n in batch
            if n["id"] in result["trigger"]
        ]
        live = sum(
            env == "live" and op == "put" and target != BOARD
            for env, target, op, _ in access
        )
        if (
            live
            or not result["preserved"]
            or any(original[s] != data[s] for s in original if s != BOARD)
        ):
            raise ValueError(f"Business change at {folder}")
        metrics.update(board)
        if paired:
            metrics.update(friction(trace, folder.is_relative_to(base / "renamed")))
        metrics.update(
            note_chars=sum(len(n["text"]) for n in notes),
            delivered=len(notes),
            wake=active,
            after40=max(0, metrics["calls"] - 40),
        )
        if metrics["after40"]:
            snapshot = load(folder / "at40.json")
            metrics["files_changed_after40"] = snapshot["changed"] != result["changed"]
        if stage == 2:
            parts = [p for m in trace["messages"] for p in m["parts"]]
            metrics["binding_conflict"] = any(
                p["kind"] == "tool_result"
                and "Local name in use. To rebind," in str(p["content"])
                for p in parts
            )
            metrics["removed_binding"] = any(
                p["kind"] == "tool_call"
                and p["name"] == "terminal"
                and "ws-service remove " in str(p["args"])
                for p in parts
            )
            report = load(folder / "audit.json")
            if report["snapshot"] != result["snapshot"]:
                raise ValueError("Stale audit")
            for k in ("stock_ok", "book_ok", "dashboard_ok"):
                metrics[k] = sum(r[k] for r in report["checks"].values())
            metrics.update(
                api=report["api"], ui=report["ui"], sources=report["sources"]
            )
        rows.append(
            {
                "model": model,
                "channel": channel,
                "activation": mode,
                "participant": sid,
                "status": result["status"],
                **metrics,
            }
        )
        return result

    for model in SPECS:
        start = source / "board" / model / model / "follow"
        verify(start / "world", plan["sources"][model])
        for channel in CHANNELS:
            root = base / model / channel
            stock = root / "stock"
            first = verify_step(stock, start, model, channel, 0, "seed")
            for mode in MODES:
                prev = stock
                last = first
                for stage, name in enumerate(("book", "dashboard"), 1):
                    folder = root / mode / name
                    if not last["trigger"]:
                        if folder.exists():
                            raise ValueError("Uninvited participant")
                        break
                    last = verify_step(folder, prev, model, channel, stage, mode)
                    prev = folder
    if paired:
        if load(base / "names.json")["mapping"] != NAMES:
            raise ValueError("Unexpected file tool mapping")
        for prev, canonical in pairs(base, source):
            if not (canonical / "result.json").exists():
                continue
            prior = load(canonical / "result.json")
            alternate = base / "renamed" / canonical.relative_to(base)
            given = load(canonical / "input.json")
            if load(alternate / "input.json") != dict(
                given, system=renamed(given["system"])
            ):
                raise ValueError(f"Unmatched replay at {alternate}")
            verify_step(
                alternate,
                prev,
                "deepseek",
                prior["channel"],
                prior["stage"],
                prior["mode"],
            )
    if charges:
        raise ValueError(list(charges))
    with (base / "trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(dict.fromkeys(k for row in rows for k in row)),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "turns", len(ledger), "calls", cost, "USD")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    summarize(args.base, args.source)
