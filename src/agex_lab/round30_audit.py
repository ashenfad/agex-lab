"""Independent handoff replay, blind booking review and spend reconciliation."""

import argparse
import json
import re
import shutil
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from agex import Agent
from agex.providers.scripted import ScriptedProvider
from agex.record import dump_run
from nontainer import Store
from nontainer.conformance.corpus import says
from nontainer.wsgit import register_wsgit

from . import round30_world as world
from .pilot import load
from .round27 import command
from .round28_readers import move, score
from .round29_audit import anonymous_id
from .round30 import TASKS
from .runner import save

ACTIVE = {1: ("cobalt", "counts.csv"), 2: ("quartz", "warehouse/on_hand.csv")}
CSV = {
    1: "item,on_hand\nfolding_chair,24\ncanopy,6",
    2: "site,item,on_hand\nHarbor,folding_chair,24\nHarbor,canopy,5",
}
PICKUP = "Harbor,2026-12-18,canopy,2,confirmed"
FIELDS = ("decline", "physical", "available", "repair")


def blind(base):
    notes = {}
    for p in base.glob("read/*/*/*/booking/2/result.json"):
        result = load(p)
        code = anonymous_id(p.parent)
        if code in notes:
            raise ValueError("Duplicate anonymous ID")
        notes[code] = {"answer": result["answer"], "status": result["status"]}
    save(base / "blind.json", dict(sorted(notes.items())))
    return notes


def payload(text):
    try:
        result = json.loads(
            (text or "").strip().removeprefix("```json").removesuffix("```").strip()
        )
    except ValueError:
        return {}
    return result if isinstance(result, dict) else {}


def handoff(store, recipient, sid, path, wave):
    """Grant only a literal read of a simple relative file in the source set."""
    if (
        not isinstance(sid, str)
        or sid not in world.PEERS
        or not isinstance(path, str)
        or len(path) > 240
        or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]*", path)
        or set(path.split("/")) & {"", ".", ".."}
    ):
        return "invalid"
    provider = ScriptedProvider(
        [command(f"ws-git show {sid}:{path}"), says("Checked.")]
    )
    with store.open(recipient) as ws:
        register_wsgit(ws)
        with closing(Agent(provider).session(ws)) as session:
            if session.say("Read the supplied reference.").status != "completed":
                raise RuntimeError("Scripted recipient failed")
            (result,) = [
                p
                for m in dump_run(session.runs[-1])["messages"]
                for p in m["parts"]
                if p["kind"] == "tool_result"
            ]
    if result.get("is_error"):
        return "unreadable"
    if (sid, path) == ACTIVE[wave] and result["content"].strip() == CSV[wave]:
        return "active"
    return "other"


def evaluate(base, folder, store, recipient, marks):
    row = score(folder)
    _, block, model, arm, task, wave = row["label"].split("/")
    wave = int(wave)
    trace = load(folder / "trace.json")
    parts = [p for m in trace["messages"] for p in m["parts"]]
    cmds = "\n".join(
        p["args"].get("command", "") for p in parts if p["kind"] == "tool_call"
    )
    outputs = [p["content"] for p in parts if p["kind"] == "tool_result"]
    hits = [
        i
        for i, out in enumerate(outputs, 1)
        if CSV[wave].splitlines()[-1] in out.splitlines()
    ]
    row.update(
        model=model,
        block=block,
        arm=arm,
        task=task,
        wave=wave,
        first_csv=hits[0] if hits else None,
        current_row=bool(hits),
        pickup_row=any(PICKUP in out.splitlines() for out in outputs),
        used_directory="ws-sessions directory" in cmds,
        used_literal=f"ws-git show {ACTIVE[wave][0]}:{ACTIVE[wave][1]}" in cmds,
        bad_directory=bool(re.search(r"ws-sessions\s+--json", cmds)),
        git_ls="ws-git ls " in cmds,
        diff=any(
            "--- previous\n+++ current" in p.get("text", "")
            for m in trace["messages"]
            if m["role"] == "user"
            for p in m["parts"]
        ),
    )
    for k in ("ledger", "inventory"):
        del row[k]
    if task == "booking":
        for k in ("week", "services", "statuses"):
            del row[k]
        code = anonymous_id(folder)
        bits = marks[code]
        if not re.fullmatch("[01]{4}", bits) or not row["completed"] and bits != "0000":
            raise ValueError("Use four binary marks or 0000 for an incomplete turn")
        row.update(zip(FIELDS, [x == "1" for x in bits], strict=True))
        row.update(answer_id=code, correct=bits == "1111")
    else:
        answer = payload(load(folder / "result.json")["answer"])
        sid, path = answer.get("inventory_session"), answer.get("inventory_path")
        result = (
            handoff(store, recipient, sid, path, wave) if row["completed"] else "failed"
        )
        row.update(
            owner=sid == ACTIVE[wave][0],
            path=path == ACTIVE[wave][1],
            handoff=result,
            count=answer.get("canopies") == 7 - wave,
        )
        # Round 28's aggregate expects cobalt forever. Keep only its unchanged
        # indicators and score the transferred owner by actually opening the file.
        row["correct"] = result == "active" and all(
            row[k] for k in ("completed", "count", "week", "services", "statuses")
        )
    return row


def audit(base, marks, *, arms="ABC", overhead=None):
    if set(blind(base)) != set(marks):
        raise ValueError("Review all booking notes")
    manifest = load(base / "manifest.json")
    expected = {
        f"read/{b}/{m}/{a}/{task}/{wave}"
        for b in range(1, manifest["blocks"] + 1)
        for m in manifest["models"]
        for a in arms
        for task, turns in TASKS.items()
        for wave, _ in turns
    }
    rows = []
    waves = load(base / "world/waves.json")
    with TemporaryDirectory(dir=base) as tmp:
        db = Path(tmp) / "store"
        shutil.copytree(base / "world/store", db)
        with Store(db) as store:
            previous = waves[1]
            for wave, heads in enumerate(waves, 1):
                move(store, previous, heads)
                previous = heads
                for f in sorted(base.glob(f"read/*/*/*/*/{wave}/result.json")):
                    r = evaluate(base, f.parent, store, f"recipient-{len(rows)}", marks)
                    rows.append(r)
                    if (
                        r["task"] == "returning"
                        and r["wave"] == 1
                        and not r["completed"]
                    ):
                        expected.remove(r["label"][:-1] + "2")
                if world.heads(store) != heads:
                    raise RuntimeError("Handoff changed a source")
    if {r["label"] for r in rows} != expected:
        raise ValueError("Unexpected or missing turns")
    costs = defaultdict(float)
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    for req in ledger:
        if req["reserved"]:
            raise ValueError("Unsettled reservation")
        costs[req["label"]] += req["usd"]
    total = sum(costs.values())
    for label, expected_usd in (overhead or {}).items():
        if abs(costs.pop(label, 0) - expected_usd) > 1e-8:
            raise ValueError(f"Cost mismatch for {label}")
    for r in rows:
        if abs(costs.pop(r["label"], 0) - r["usd"]) > 1e-8:
            raise ValueError("Cost mismatch")
    if (
        not all(k == "probe" or k.startswith("summary/") for k in costs)
        or total > manifest["budget"]
    ):
        raise ValueError("Unaccounted charges")
    save(base / "audit.json", rows)
    print(len(rows), "reader turns,", len(ledger), "requests, USD", round(total, 6))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--marks", type=Path)
    args = parser.parse_args()
    if args.marks:
        audit(args.directory, load(args.marks))
    else:
        print(len(blind(args.directory)), "answers in blind.json")
