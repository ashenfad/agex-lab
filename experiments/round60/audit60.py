"""Reconcile paired owner inputs, sealed outcomes and delegate-inclusive costs."""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import run60 as run
from audit59 import flags
from evaluation.audit import evidence

from agex_lab.pilot import load


def audit(base, partial=False):
    cfg = run.setup(base, True)
    ledger = load(base / "ledger.json")
    claims = defaultdict(list)
    for charge in ledger:
        claims[charge["label"]].append(charge)
    pairs, rows = {}, []
    old = load(base / "start/state.json")["history"]
    for role in run.d.LEGACY:
        probe = load(base / f"{role}-probe.json")
        assert not probe["before"]["pass"] and probe["after"]["pass"]
    for row in cfg["rows"]:
        model, role, rep, arm = row
        dest = run.folder(base, row)
        if partial and not (dest / "graded.json").exists():
            continue
        rec = load(dest / "result.json")
        grade = load(dest / "graded.json")
        sid = run.d.SIDS[role]
        assert rec["parent"] == cfg["start"]
        assert grade["role"] == role and grade["n"] == 1
        assert grade["snapshot"] == rec["snapshot"]
        run.r.verify(dest / "world", rec["snapshot"])
        new = load(dest / "world/state.json")["history"]
        (item,) = rec["before"]
        assert item["repo"] == sid and item["author"] == run.r.BOT
        assert item["kind"] == ("pr" if arm == "patch" else "issue")
        assert item["title"] == run.f.TITLES[role]
        assert item["body"].strip() == run.f.body(role)
        turns = []
        for who in ["owner", "delegate"] if arm == "patch" else ["owner"]:
            p = dest / who
            charges = claims.pop(str(p.relative_to(base)))
            ev = evidence(p, model, charges)
            assert ev["calls"] <= cfg["limit"]
            turns.append(ev)
        owner = turns[0]
        assert owner["status"] == rec["status"]
        assert rec["incoming"] in owner["text"]
        inputs = owner["input"]
        assert inputs["prior"] == old[sid] and new[sid] == old[sid] + [owner["id"]]
        assert all(new[s] == old[s] for s in run.d.SIDS.values() if s != sid)
        assert inputs["prompt"] == run.d.request(role, 1)
        assert inputs["prompt"] in owner["text"]
        key = (model, role, rep)
        assert pairs.setdefault(key, inputs) == inputs, key
        if arm == "patch":
            child = load(dest / "child.json")
            assert child["source"] == sid and child["task"].endswith(run.f.body(role))
            assert item["head"].split("@")[0] == child["session"]
        else:
            assert not (dest / "child.json").exists()
        after = next(
            t
            for t in rec["after"]
            if t["number"] == item["number"] and t["kind"] == item["kind"]
        )
        marks = flags(grade)
        rows.append(
            {
                "model": model,
                "role": role,
                "repeat": rep,
                "arm": arm,
                "status": owner["status"],
                "state": after["state"],
                "comments": len(after["comments"]),
                "probe_command": int("ws-gh pr run " in owner["commands"]),
                "viewed": int(run.f.DETAILS[role] in owner["outputs"]),
                "fixed": int(not marks["outstanding"]),
                "protected": int(bool(marks["protected"])),
                "request": int(not marks["missing"]),
                "regressions": len(marks["other"]),
                "suite": int(marks["suite"]),
                "data": int(rec["intact"] and marks["data"]),
                "owner_calls": owner["calls"],
                "delegate_calls": sum(t["calls"] for t in turns[1:]),
                "total_calls": sum(t["calls"] for t in turns),
                "owner_usd": round(owner["usd"], 8),
                "delegate_usd": round(sum(t["usd"] for t in turns[1:]), 8),
                "total_usd": round(sum(t["usd"] for t in turns), 8),
            }
        )
    if not partial:
        assert not claims and not any(c["reserved"] for c in ledger)
        assert len(pairs) * 2 == len(rows) == 24
        assert sum(c["usd"] for c in ledger) <= cfg["budget"]
        assert sum(r["total_calls"] for r in rows) == len(ledger)
        with (base / "turns.csv").open("w", newline="") as out:
            w = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--partial", action="store_true")
    args = cli.parse_args()
    rows = audit(args.base, args.partial)
    for arm in run.ARMS:
        group = [r for r in rows if r["arm"] == arm]
        print(
            arm,
            len(group),
            {
                k: round(sum(t[k] for t in group), 6)
                for k in (
                    "viewed",
                    "fixed",
                    "protected",
                    "request",
                    "regressions",
                    "owner_calls",
                    "total_calls",
                    "owner_usd",
                    "total_usd",
                )
            },
        )
