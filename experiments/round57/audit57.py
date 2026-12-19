"""Reconcile shared and branched turns, deliveries, archived projects and spend."""

import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

import run57 as run
from evaluation.audit import evidence
from fixture import OWNER
from nontainer import Ref
from run56 import BOT

from agex_lab.pilot import load
from agex_lab.worlds.snapshots import verify


def commands(messages):
    results = {
        p["call_id"]: (i, p)
        for i, m in enumerate(messages)
        for p in m["parts"]
        if p["kind"] == "tool_result"
    }
    for i, m in enumerate(messages):
        for p in m["parts"]:
            if p["kind"] != "tool_call" or p["name"] != "terminal":
                continue
            end, out = results[p["call_id"]]
            yield i, end, p["args"].get("command", ""), out["content"], out["is_error"]


def probes(messages):
    calls = list(commands(messages))
    attempts = [r for r in calls if re.search(r"\bws-gh pr run \d+\b", r[2])]
    decisions = [
        i
        for i, _, cmd, _, _ in calls
        if re.search(r"\bws-gh pr (?:comment|merge|close) \d+\b", cmd)
    ]
    # A later assistant message gives the model an opportunity to see the result.
    # The transcript cannot establish what the model understood.
    flags = [
        not err
        and not any(
            t in out
            for t in (
                "[exit code ",
                "Project unavailable",
                "PR commands unavailable",
                "Traceback (most recent call last)",
            )
        )
        for _, _, _, out, err in attempts
    ]
    python_results = [
        end
        for ((_, end, cmd, _, _), ok) in zip(attempts, flags, strict=True)
        if ok and re.search(r"ws-gh pr run [0-9]+ -- python\b", cmd)
    ]
    return {
        "python_before_decision": bool(
            python_results and decisions and min(python_results) < min(decisions)
        ),
        "grant_denied": any("PR commands unavailable" in c[3] for c in calls),
        "check_gate": any(
            re.search(r"Run ws-gh pr checks [0-9]+ before merging", c[3]) for c in calls
        ),
        "probes": len(attempts),
        "probe_clean_calls": sum(flags),
        "probe_before_decision": bool(
            attempts and decisions and attempts[-1][1] < min(decisions)
        ),
        "probe_batched": any(
            start <= d < end for start, end, *_ in attempts for d in decisions
        ),
        "env_from": any("ws-env run --from " in c[2] for c in calls),
        "unavailable": any("Project unavailable" in c[3] for c in calls),
        "owner_hint": any(
            "After diff, probe the combined project" in c[3] for c in calls
        ),
        "checked": any(re.search(r"ws-gh pr checks \d+", c[2]) for c in calls),
        "merge_attempt": any(re.search(r"ws-gh pr merge \d+", c[2]) for c in calls),
        "closed_error": any("Already closed" in c[3] for c in calls),
    }


def summarize(base, folder, arm, row, prev, charges, partial):
    model, case, rep, _ = row
    rec = load(folder / "result.json")
    i = rec["stage"]
    review = i % 2 == 0
    role = "review" if review else "owner"
    speaker, recipient = (BOT, OWNER) if review else (OWNER, BOT)
    src = folder / "world"
    verify(src, rec["snapshot"])
    state = load(src / "state.json")
    parent = load(prev / "state.json")
    assert verify(prev) == rec["parent"]
    assert (state["databases"] == parent["databases"]) == rec["db_intact"]
    if review:
        assert rec["db_intact"]
    if i:
        last = load(prev.parent / "result.json")
        assert last["items"] == rec["before"]
        incoming = last["notes"].get(speaker, [])
    else:
        assert rec["before"] == []
        incoming = []
    paths = [folder / role]
    if (folder / "child.json").exists():
        assert review
        paths.append(folder / "delegate")
    turns = [evidence(p, model, charges.pop(str(p.relative_to(base)))) for p in paths]
    main = turns[0]
    prior = parent["history"].get(speaker, [])
    assert prior == main["input"]["prior"]
    assert state["history"][speaker] == prior + [main["id"]]
    assert main["status"] == rec["status"]
    assert all(t["calls"] <= run.prior.LIMIT for t in turns)
    assert all(n["text"] in main["text"] for n in incoming)
    if review:
        assert (
            main["input"]["prompt"] is None
            and f"Review the {OWNER} project now." in main["text"]
        )
    else:
        assert (
            main["input"]["prompt"] == run.PROMPTS[i // 2]
            and run.PROMPTS[i // 2] in main["text"]
        )
    items = rec["items"]
    added = items[len(rec["before"]) :]
    notes = rec["notes"].get(recipient, [])
    if added and review:
        assert notes
    report = {
        "model": model,
        "case": case,
        "repeat": rep,
        "arm": arm,
        "stage": i,
        "role": role,
        "status": main["status"],
        "delegate": len(turns) > 1,
        "complete_turns": all(t["status"] == "completed" for t in turns),
        "main_calls": main["calls"],
        "delegate_calls": sum(t["calls"] for t in turns[1:]),
        "calls": sum(t["calls"] for t in turns),
        "usd": round(sum(t["usd"] for t in turns), 9),
        "tools": sum(t["tools"] for t in turns),
        "errors": sum(t["errors"] for t in turns),
        "incoming": len(incoming),
        "notices": len(notes),
        "issues": sum(r["kind"] == "issue" for r in added),
        "prs": sum(r["kind"] == "pr" for r in added),
        "pending_pr": sum(
            r["kind"] == "pr" and r["state"] == "open" for r in rec["before"]
        ),
        "merged": sum(r["state"] == "merged" for r in items)
        - sum(r["state"] == "merged" for r in rec["before"]),
        "open": sum(r["state"] == "open" for r in items),
        "comments": sum(len(r["comments"]) for r in items)
        - sum(len(r["comments"]) for r in rec["before"]),
        "delegate_cap": "Only one repair delegate" in main["outputs"],
        "live_puts": sum(e == "live" and op == "put" for e, _, op, _ in rec["access"]),
        "db_intact": rec["db_intact"],
        **probes(load(folder / role / "trace.json")["messages"]),
    }
    if partial and not (folder / "grade.json").exists():
        return report
    grade = load(folder / "grade.json")
    assert grade["snapshot"] == rec["snapshot"] and grade["stage"] == i
    if review:
        submitted = grade["offers"]
        assert len(submitted) == sum(
            r["kind"] == "pr" and r["state"] == "open" for r in added
        )
        for o in submitted:
            r = items[o["number"] - 1]
            assert str(Ref.at_tag(r["tag"], r["snapshot"])) == o["ref"]
        report["sound_pr"] = sum(o["grade"]["complete"] for o in submitted)
        report["durable_pr"] = sum(o["grade"].get("durable", False) for o in submitted)
    else:
        data = grade["project"]
        if i == 1:
            data.pop("feature", None)
        report.update(
            {
                k: data.get(k)
                for k in (
                    "complete",
                    "correct",
                    "suite",
                    "seed",
                    "trim",
                    "feature",
                    "display",
                    "ui_identity",
                    "ui_conflict",
                    "durable",
                    "original",
                    "partial",
                    "reference",
                )
            }
        )
    return report


def audit(base, partial=False):
    assert (base / "protocol.json").is_file()
    assert all((base / "starts" / case).is_dir() for case in run.CASES)
    cfg = run.setup(base, True)
    charges = defaultdict(list)
    ledger = load(base / "ledger.json")
    assert sum(c["usd"] for c in ledger) <= cfg["budget"] == 6
    for c in ledger:
        charges[c["label"]].append(c)
    rows = []
    for row in cfg["rows"]:
        canonical = []
        for slot, arm in enumerate(row[3]):
            paths = run.stages(base, row, arm)
            for i, folder in enumerate(paths):
                if i == 0 and slot:
                    continue
                if partial and not (folder / "result.json").exists():
                    break
                if i == 1:
                    canonical.append(load(folder / "owner/input.json"))
                previous = paths[i - 1] / "world" if i else base / "starts" / row[1]
                rows.append(
                    summarize(
                        base,
                        folder,
                        arm if i else "shared",
                        row,
                        previous,
                        charges,
                        partial,
                    )
                )
                assert rows[-1]["stage"] == i
        if len(canonical) == 2:
            assert canonical[0] == canonical[1]
    if not partial:
        for case in run.CASES:
            control = load(base / (case + "-baseline.json"))
            assert control["complete"] == (case == "clean")
        assert not charges and not any(c["reserved"] for c in ledger)
        assert len(rows) == 84 and sum(r["calls"] for r in rows) == len(ledger)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--partial", action="store_true")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    rows = audit(args.base, args.partial)
    print(Counter((r["stage"], r["status"]) for r in rows))
    print(
        sum(r["calls"] for r in rows),
        "calls",
        round(sum(r["usd"] for r in rows), 5),
        "USD",
    )
    if args.csv:
        if args.partial:
            parser.error("Only export complete rounds")
        with args.csv.open("w", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(rows)
