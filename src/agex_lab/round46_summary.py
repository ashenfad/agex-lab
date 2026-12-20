"""Reconcile the local ledger, turn histories and offline dashboard checks."""

import argparse
import csv
import tomllib
from collections import defaultdict
from pathlib import Path

from .pilot import load
from .round45 import SPECS, TARGET
from .round45_review import branch
from .round46 import FOLLOW, HOME, OWNER, PEERS, TASK
from .worlds.snapshots import verify


def offers(folder, sid, turn):
    shared = [
        p
        for p in turn["changed"]
        if p.startswith("shared/") and p.endswith("/service.toml")
    ]
    routes = []
    with branch(folder) as world, world.session(sid) as (ws, *_):
        for path in shared:
            service = tomllib.loads(ws.files.read(path).decode())["service"]
            routes.extend(service["routes"])
    return {
        "routes": len(routes),
        "get_only": bool(routes) and all(route.startswith("GET ") for route in routes),
        "app_changed": any(p.startswith("app/") for p in turn["changed"]),
        "replied": any(
            n["label"] == "session " + sid for n in turn["pending"].get(HOME, [])
        ),
    }


def summarize(base):
    charges = defaultdict(list)
    ledger = load(base / "ledger.json")
    if sum(row["usd"] for row in ledger) > TARGET:
        raise ValueError("Spending limit")
    for c in ledger:
        charges[c["label"]].append(c)
    records = []
    manifest = load(base / "manifest.json")
    for space in (base, base / "extended"):
        if not space.exists():
            continue
        extended = space != base
        cap = load(space / "manifest.json")["output"] if extended else 6144
        for builder, key in manifest["sources"].items():
            for reader in ["deepseek"] if extended else SPECS:
                root = space / builder / reader
                parent = key
                recipients = []
                history = []
                for sid, step in [(HOME, "first"), *PEERS.items(), (HOME, "follow")]:
                    folder = root / step
                    if step != "first" and (
                        (sid == HOME and not recipients)
                        or (sid != HOME and sid not in recipients)
                    ):
                        if folder.exists():
                            raise ValueError(f"Unexpected stage {folder}")
                        continue
                    turn = load(folder / "result.json")
                    verify(folder / "world", turn["snapshot"])
                    attempt = folder / turn["attempt"]
                    trace = load(attempt / "trace.json")
                    given = load(attempt / "input.json")
                    calls = charges.pop(str(attempt.relative_to(base)))
                    model = reader if sid == HOME else builder
                    # agex appends an unmetered assistant notice after exhausting
                    # the step budget. Check every actual provider response.
                    answers = [m for m in trace["messages"] if m["role"] == "assistant"]
                    if (
                        turn["status"] == "failed"
                        and answers[-1]["model"] is None
                        and not answers[-1]["usage"]
                        and answers[-1]["parts"][0]["text"].startswith(
                            "[turn ended early:"
                        )
                    ):
                        answers.pop()
                    models = {m["model"] for m in answers}
                    if (
                        models != {SPECS[model].split(":", 1)[1]}
                        or given["model"] != model
                        or given["prompt"]
                        != {"first": TASK, "follow": FOLLOW}.get(step, OWNER)
                        or given["sid"] != sid
                        or turn["run"] != trace["run_id"]
                        or turn["parent"] != parent
                        or turn["calls"] != len(calls)
                        or len(answers) != len(calls)
                        or turn["usd"] != sum(c["usd"] for c in calls)
                        or any(c["reserved"] for c in calls)
                        or trace["status"] != turn["status"]
                        or (sid == HOME and given["history"] != history)
                    ):
                        raise ValueError(f"Changed input or ledger for {attempt}")
                    messages = "\n".join(
                        p["text"]
                        for m in trace["messages"]
                        if m["role"] == "user"
                        for p in m["parts"]
                        if p["kind"] == "text"
                    )
                    if any(n["text"] not in messages for n in given["inbox"]):
                        raise ValueError(f"Missing inbox delivery at {attempt}")
                    parent = turn["snapshot"]
                    if step == "first":
                        history.append(turn["run"])
                        recipients = [
                            s
                            for s in PEERS
                            if any(
                                n["label"] == "session " + HOME
                                for n in turn["pending"].get(s, [])
                            )
                        ]
                    parts = [p for m in trace["messages"] for p in m["parts"]]
                    tools = [p for p in parts if p["kind"] == "tool_result"]
                    commands = [
                        p["args"]["command"]
                        for p in parts
                        if p["kind"] == "tool_call"
                        and p["name"] == "terminal"
                        and isinstance(p["args"], dict)
                        and "command" in p["args"]
                    ]
                    metrics = {
                        key: sum(key in cmd for cmd in commands)
                        for key in (
                            "ws-sessions directory",
                            "ws-commons",
                            "ws-git",
                            "ws-sessions send",
                            "ws-service use",
                        )
                    }
                    row = {
                        "builder": builder,
                        "integrator": reader,
                        "cap": cap,
                        "stage": step,
                        "actor": model,
                        "case": str(folder.relative_to(base)),
                        "status": turn["status"],
                        "calls": len(calls),
                        "tools": len(tools),
                        "errors": sum(p["is_error"] for p in tools),
                        "last_output": calls[-1]["output_tokens"],
                        "seconds": turn["seconds"],
                        "usd": round(turn["usd"], 8),
                        "inbox": len(given["inbox"]),
                        "contacted": len(recipients) if step == "first" else "",
                        "writes": turn["writes"],
                        "preserved": turn["preserved"],
                        **metrics,
                    }
                    if sid == HOME:
                        audit = load(folder / "audit-ui.json")
                        checks = audit["checks"].values()
                        row.update(
                            sources=audit["sources"],
                            bindings=len(audit["bindings"]),
                            catalog=len(audit["catalog"]),
                            correct=sum(c["values"] for c in checks),
                            live_checks=sum(c["live"] for c in checks),
                            live=audit["live"],
                        )
                    else:
                        row.update(offers(folder, sid, turn))
                    records.append(row)
    for label in charges:
        if (
            not (base / label / "turn.json").exists()
            or load(base / label / "turn.json")["status"] == "completed"
        ):
            raise ValueError(f"Unaccounted spend {label}")
    with (base / "trials.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(dict.fromkeys(k for row in records for k in row)),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(records)
    print(
        len(records),
        "turns",
        len(ledger),
        "calls",
        sum(c["usd"] for c in ledger if not c["reserved"]),
        "settled",
        sum(c["usd"] for c in ledger),
        "including reserves",
    )
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    summarize(parser.parse_args().base)
