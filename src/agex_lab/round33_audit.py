"""Grade paired delivery, file replay and effort before tool-free debriefs."""

import argparse
import csv
import re
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from nontainer import Store
from nontainer.wsgit import register_wsgit

from .interfaces import freeze
from .pilot import load
from .round28_readers import move
from .round30_audit import ACTIVE, CSV, evaluate, payload
from .round31_audit import measures
from .round33 import MODES

CAT = "cat /commons/memory/MEMORY.md"


def inspect(base, folder, store, heads, index, calls, limit):
    row = evaluate(base, folder, store, f"recipient-{index}", {})
    row.update(measures(folder, calls, limit))
    arm, kind = row["arm"].split("-")
    trace = load(folder / "trace.json")
    user = "\n".join(
        part["text"]
        for m in trace["messages"]
        if m["role"] == "user"
        for part in m["parts"]
        if part["kind"] == "text"
    )
    parts = [part for m in trace["messages"] for part in m["parts"]]
    commands = [x["args"].get("command", "") for x in parts if x["kind"] == "tool_call"]
    if kind in MODES:
        initial = base / f"read/{row['block']}/{row['model']}/{arm}-initial/returning/1"
        if (initial / "trace.json").read_bytes() != (
            folder.parent / "1/trace.json"
        ).read_bytes():
            raise ValueError("Unmatched prior history")
    expected = {
        "diff": "--- previous\n+++ current",
        "additions": "New and updated lines",
        "snapshot": "Current contents",
    }.get(kind, "Initial contents")
    if expected not in user or not row["watch"]:
        raise ValueError(f"Missing expected watch in {folder}")
    if row["truncated"] and f"[truncated, run: {CAT}]" not in user:
        raise ValueError("Bad recovery hint")
    row.update(
        curator=arm,
        kind=kind,
        thursday="Thursday" in user,
        cat=any(CAT in c for c in commands),
        tried_local=any(
            re.search(r"cat\s+(?:/workspace/)?\.memory/", c) for c in commands
        ),
        saw_thursday=any(
            "Thursday" in x["content"] for x in parts if x["kind"] == "tool_result"
        ),
        listing_error=any(
            "is not a ws-git command" in x["content"] and "ls" in x["content"]
            for x in parts
            if x["kind"] == "tool_result"
        ),
    )
    # Only replay a checked literal pin. Do not relax the strict rubric.
    owner, path = ACTIVE[row["wave"]]
    pin = f"{owner}@{heads[owner]}"
    answer = payload(load(folder / "result.json")["answer"])
    pinned = False
    if (
        row["completed"]
        and answer.get("inventory_session") == pin
        and answer.get("inventory_path") == path
    ):
        with store.open(f"pin-{index}") as ws:
            register_wsgit(ws)
            out = ws.terminal(f"ws-git show {pin}:{path}")
            pinned = bool(out) and out.stdout.strip() == CSV[row["wave"]]
    row["pinned"] = pinned
    row["usable"] = row["correct"] or (
        pinned and all(row[k] for k in ("count", "week", "services", "statuses"))
    )
    return row


def report(base):
    manifest = load(base / "manifest.json")
    src = Path(manifest["source"])
    ledger = load(base / "ledger.json") if manifest["live"] else []
    if (
        any(r["reserved"] for r in ledger)
        or sum(r["usd"] for r in ledger) > manifest["budget"]
    ):
        raise ValueError("Unsettled requests or budget exceeded")
    counts = Counter(r["label"] for r in ledger)
    groups = [
        (b, m, a)
        for b in range(1, manifest["blocks"] + 1)
        for m in manifest["models"]
        for a in "DS"
    ]
    rows = []
    with TemporaryDirectory(dir=base) as tmp:
        db = Path(tmp) / "store"
        shutil.copytree(src / "world/store", db)
        waves = load(src / "world/waves.json")
        previous = waves[1]
        with Store(db) as store:
            for wave, heads in enumerate(waves, 1):
                move(store, previous, heads)
                previous = heads
                for block, model, arm in groups:
                    prefix = f"read/{block}/{model}/{arm}-"
                    for kind in ["initial"] if wave == 1 else ["fresh", *MODES]:
                        if (
                            kind in MODES
                            and load(
                                base / (prefix + "initial/returning/1/result.json")
                            )["status"]
                            != "completed"
                        ):
                            continue
                        task = "fresh" if kind == "fresh" else "returning"
                        label = f"{prefix}{kind}/{task}/{wave}"
                        row = inspect(
                            base,
                            base / label,
                            store,
                            heads,
                            len(rows),
                            counts[label],
                            manifest["max_steps"],
                        )
                        if (
                            row["label"] != label
                            or abs(
                                sum(r["usd"] for r in ledger if r["label"] == label)
                                - row["usd"]
                            )
                            > 1e-8
                        ):
                            raise ValueError("Charge mismatch")
                        rows.append(row)
    if manifest["live"] and set(counts) != {r["label"] for r in rows}:
        raise ValueError("Unaccounted calls")
    freeze(base / "effort.json", rows)
    freeze(base / "notes.json", [])
    columns = [
        "block",
        "model",
        "curator",
        "kind",
        "completed",
        "correct",
        "pinned",
        "usable",
        "week",
        "count",
        "truncated",
        "thursday",
        "cat",
        "tried_local",
        "saw_thursday",
        "guessed_listing",
        "listing_error",
        "calls",
        "tool_calls",
        "tool_errors",
        "seconds",
        "usd",
    ]
    with (base / "baseline.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=columns, extrasaction="ignore", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)
    print(
        len(rows),
        "turns",
        len(ledger),
        "calls",
        round(sum(r["usd"] for r in ledger), 6),
        "USD",
    )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    report(parser.parse_args().base)
