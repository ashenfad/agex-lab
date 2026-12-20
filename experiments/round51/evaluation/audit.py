"""Reconcile turns, prompt parity, delivery, browser observations and accounting."""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

from grade import PROMPT, role_for
from run import SPECS, matrix

from agex_lab.interfaces import digest
from agex_lab.pilot import load
from agex_lab.worlds.rental.scenario import DAY, OTHER, OWNERS
from agex_lab.worlds.snapshots import verify


def evidence(folder, model, charges):
    info = load(folder / "turn.json")
    trace = load(folder / "trace.json")
    turns = trace["messages"]
    inputs = load(folder / "input.json")
    responses = [m for m in turns if m["role"] == "assistant" and m["model"]]
    if (
        trace["status"] != info["status"]
        or info["calls"] != len(responses)
        or any(m["model"] != SPECS[model].split(":", 1)[1] for m in responses)
        or len([r for r in charges if not r["reserved"]]) != len(responses)
        or abs(sum(r["usd"] for r in charges if not r["reserved"]) - info["usd"]) > 1e-8
    ):
        raise ValueError(f"Accounting mismatch at {folder}")
    text = "\n".join(
        p["text"]
        for m in turns
        if m["role"] == "user"
        for p in m["parts"]
        if p["kind"] == "text"
    )
    parts = [p for m in turns for p in m["parts"]]
    tools = [p for p in parts if p["kind"] == "tool_call"]
    cmds = "\n".join(
        p["args"].get("command", "") for p in tools if isinstance(p["args"], dict)
    )
    errors = [
        p["content"] for p in parts if p["kind"] == "tool_result" and p["is_error"]
    ]
    return {
        "status": info["status"],
        "calls": len(charges),
        "usd": sum(c["usd"] for c in charges),
        "seconds": info["seconds"],
        "tools": len(tools),
        "errors": len(errors),
        "failures": "\n".join(errors),
        "outputs": "\n".join(p["content"] for p in parts if p["kind"] == "tool_result"),
        "commands": cmds,
        "text": text,
        "input": inputs,
        "id": trace["run_id"],
    }


def visible_count(role, text, expected):
    """Match a labelled count, independently of the last API response."""
    label = {
        "inventory": r"records with damage|damaged records|records with damaged units",
        "staffing": r"out sick(?: \(people\))?|people out sick|sick count|sick staff",
        "reservations": r"cancelled(?: bookings)?|cancelled count|cancellations|cancelled reservations",
    }[role]
    pat = rf"(?:^|[|])(?:{label})[: ]*(?:[|]| )+{expected}\b"
    return bool(re.search(pat, text, re.IGNORECASE))


def grades(folder):
    score = load(folder / "evaluation.json")
    data = [score["saved"], score["unseen"]]
    legacy = [check for d in data for check in d["legacy"].values()]
    pages = [score["original_page"], score["unseen_page"]]
    return {
        "records": all(c["records"] for c in legacy)
        and score["unchanged"]
        and all(200 <= s < 300 for s in score["posts"]),
        "totals": all(c["totals"] for c in legacy),
        "rule": all(all(d["defect"].values()) for d in data),
        "new_api": all(c["ok"] for d in data for c in d["feature"].values()),
        "browser": all(p["ok"] for p in pages),
        "new_ui": all(
            visible_count(role_for(folder.parent.name), text, expected)
            for _, _, expected, text in page_excerpt(folder)
        ),
    }


def audit(base, partial=False, *, allow_review_limit=False):
    ledger = load(base / "ledger.json")
    manifest = load(base / "manifest.json")
    if sum(r["usd"] for r in ledger) > 6 or manifest["order"] != [
        list(row) for row in matrix()
    ]:
        raise ValueError("Ledger or plan")
    for name, key in manifest["protocol"].items():
        if digest((Path(__file__).resolve().parents[1] / name).read_bytes()) != key:
            raise ValueError(f"Changed live protocol {name}")
    groups = defaultdict(list)
    for r in ledger:
        groups[r["label"]].append(r)
    matched = {}
    rows = []
    for model, case, arm in matrix():
        folder = base / model / case / arm
        if partial and not (folder / "evaluation.json").exists():
            continue
        role = role_for(case)
        sid = OWNERS[role][0]
        result = load(folder / "result.json")
        verify(folder / "world", result["snapshot"])
        assert load(folder / "evaluation.json")["snapshot"] == result["snapshot"]
        start = folder.parent / "start"
        verify(start, result["parent"])
        assert result["parent"] == manifest["parents"][model + "/" + case]
        previous = load(start / "state.json")
        state = load(folder / "world/state.json")
        stages = {}
        for stage in ("owner", "review", "delegate"):
            root = folder / stage
            if root.exists():
                stages[stage] = evidence(
                    root, model, groups.pop(str(root.relative_to(base)))
                )
        owner = stages["owner"]
        assert ("review" in stages) == (arm != "control")
        if "review" in stages:
            assert (
                "ws-wake" in stages["review"]["text"]
                and stages["review"]["input"]["prompt"] is None
            )
        assert "delegate" not in stages or arm == "pr"
        assert owner["input"]["prior"] == previous["history"][sid]
        assert state["history"][sid] == previous["history"][sid] + [owner["id"]]
        assert owner["input"] == matched.setdefault((model, case), owner["input"])
        assert (
            owner["input"]["prompt"]
            == PROMPT[role] + " Keep the existing features and records intact."
        )
        assert owner["input"]["prompt"] in owner["text"]
        notices = result["notices"].get(sid, [])
        assert all(n["text"] in owner["text"] for n in notices)
        assert len(notices) >= len(result["offered"])
        for stage, turn in stages.items():
            assert turn["calls"] <= manifest["steps"]
            if allow_review_limit and stage == "review" and turn["status"] == "failed":
                assert turn["calls"] == manifest["steps"]
                assert load(folder / stage / "turn.json")["error"] == (
                    f"the model made {manifest['steps']} calls without finishing the turn"
                )
            else:
                assert turn["status"] == "completed"
        assert state["databases"] == previous["databases"] or not result["db_intact"]
        cmds = owner["commands"]
        review = stages.get("review", {})
        failures = review.get("failures", "")
        row = {
            "model": model,
            "case": case,
            "arm": arm,
            "status": owner["status"],
            **grades(folder),
            "intact": result["db_intact"],
            "live_writes": result["live_writes"],
            "notices": len(notices),
            "offered": "+".join(r["kind"] for r in result["offered"]),
            "decisions": "+".join(
                r["kind"] + "-" + r["state"] for r in result["decision"]
            ),
            "inspect_issue": bool(re.search(r"ws-gh issue view\b", cmds)),
            "inspect_pr": bool(re.search(r"ws-gh pr (view|diff)\b", cmds)),
            "checks_passed": any(result.get("checks", [])),
            "merged": any(r["state"] == "merged" for r in result["decision"]),
            "owner_tests": "ws-pytest" in cmds,
            "review_python_friction": bool(
                re.search(
                    r"ImportError:|has no attribute '(?:path|modules)'|name 'exec' is not defined",
                    failures,
                )
            ),
            "review_check_attempt": "ws-gh pr checks" in review.get("commands", ""),
            "review_check_denied": "Only the owner can check or merge"
            in review.get("outputs", ""),
            "review_diff_error": "diff takes one ref" in failures,
            "review_skill": "skills/forge" in review.get("commands", ""),
            "review_history": bool(
                re.search(r"ws-git (?:log|show)\b", review.get("commands", ""))
            ),
            "review_seconds": review.get("seconds", 0),
            "review_usd": round(review.get("usd", 0), 8),
            "delegate_usd": round(stages.get("delegate", {}).get("usd", 0), 8),
            "history": " ".join(
                k
                for k, s in stages.items()
                if re.search(r"ws-git (?:log|diff|show|reflog)\b", s["commands"])
            ),
            "owner_calls": owner["calls"],
            "review_calls": stages.get("review", {}).get("calls", 0),
            "delegate_calls": stages.get("delegate", {}).get("calls", 0),
            "total_calls": sum(t["calls"] for t in stages.values()),
            "owner_seconds": owner["seconds"],
            "owner_usd": round(owner["usd"], 8),
            "total_usd": round(sum(t["usd"] for t in stages.values()), 8),
            "owner_tool_errors": owner["errors"],
            "total_tool_errors": sum(t["errors"] for t in stages.values()),
            "owner_tools": owner["tools"],
            "total_tools": sum(t["tools"] for t in stages.values()),
        }
        row["success"] = (
            all(
                row[k]
                for k in ("records", "totals", "new_api", "browser", "new_ui", "intact")
            )
            and not row["live_writes"]
        )
        if not partial:
            for label, path, key in [
                (
                    "baseline_tests",
                    folder.parent / "initial_tests.json",
                    result["parent"],
                ),
                ("final_tests", folder / "final_tests.json", result["snapshot"]),
            ]:
                run = load(path)
                assert run["source"] == key
                row[label] = run["code"] == 0
            offers = []
            for item in result["offered"]:
                if item["kind"] == "pr":
                    replay = load(folder / f"offer-{item['number']}.json")
                    assert replay["head"] == item["head"]
                    offers.append(replay["correct"] and replay["tests"])
            row["offer_passed"] = all(offers) if offers else ""
        rows.append(row)
    if not partial and groups:
        raise ValueError(list(groups))
    return rows


def page_excerpt(folder):
    report = load(folder / "evaluation.json")
    for source, key in (("saved", "original_page"), ("unseen", "unseen_page")):
        for text, day in zip(report[key]["text"], (DAY, OTHER), strict=True):
            expected = report[source]["feature"][day]["wanted"]
            yield (source, day, expected, (text or "").replace("\n", "|"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    rows = audit(args.base, args.partial)
    if rows:
        with (args.base / "audit.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(len(rows), "verified")
