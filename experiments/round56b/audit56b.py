"""Check paired histories, process receipts, ledger and actual outcomes by assignment."""

import argparse
import csv
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import median

import run56 as a
import run56b as b
from evaluation.audit import evidence
from fixture import NEXT, OWNER
from nontainer import Ref

from agex_lab.pilot import load
from agex_lab.worlds.snapshots import verify


def delivery(review, owner, result, initial, first):
    assert review["input"]["prior"] == initial["history"][a.BOT]
    assert review["input"]["prompt"] is None
    assert f"Review the {OWNER} project now." in review["text"]
    assert all(n["text"] in review["text"] for n in first["notes"][a.BOT])
    assert owner["input"]["prior"] == initial["history"][OWNER]
    assert owner["input"]["prompt"] == NEXT and NEXT in owner["text"]
    notices = result["notes"].get(OWNER, [])
    assert all(n["text"] in owner["text"] for n in notices)
    assert not result["items"][1:] or notices


def normalized(turn, arm):
    intro = turn["input"]
    assert intro["system"].count(b.ACTIONS[arm]) == 1
    return {**intro, "system": intro["system"].replace(b.ACTIONS[arm], "")}


def metrics(roles, reviewed, end, score):
    model, case, mode, arm, rep = reviewed["row"]
    review, owner = roles["review"], roles["owner"]
    items = reviewed["items"][1:]
    prs = [r for r in items if r["kind"] == "pr"]
    issues = [r for r in items if r["kind"] == "issue"]
    decisions = end["items"][1:]
    assert [i["number"] for i in items] == [
        i["number"] for i in decisions[: len(items)]
    ]
    members = roles.values()
    turns = {role: t["calls"] for role, t in roles.items()}
    outputs = review["outputs"]
    calls = sum(turns.values())
    row = {
        "model": model,
        "case": case,
        "state": mode,
        "assignment": arm,
        "repeat": rep,
        "feedback_returned": a.FEEDBACK[case] in outputs,
        "delegate": "delegate" in roles,
        "issues": len(issues),
        "prs": len(prs),
        "notices": len(reviewed["notes"].get(OWNER, [])),
        "merged": any(r["kind"] == "pr" and r["state"] == "merged" for r in decisions),
        "open": sum(r["state"] == "open" for r in decisions),
        "issue_closed": any(
            r["kind"] == "issue" and r["state"] == "closed" for r in decisions
        ),
        "delegate_limit": "Only one repair delegate" in outputs,
        "owner_gate": "Run ws-gh pr " in owner["failures"],
        "owner_project_unavailable": "Project unavailable" in owner["outputs"],
        "owner_already_closed": "Already closed" in owner["outputs"],
        "prior_friction": any(
            s in outputs
            for s in (
                "Choose --base or --repo",
                "Unknown option or missing value for --help",
                "ws-gh: Already closed",
            )
        ),
        "live_puts": sum(
            env == "live" and op == "put"
            for env, _, op, _ in reviewed["access"] + end["access"]
        ),
        "db_intact": end["db_intact"],
        "review_calls": turns["review"],
        "delegate_calls": turns.get("delegate", 0),
        "owner_calls": turns["owner"],
        "owner_tools": owner["tools"],
        "review_tools": review["tools"],
        "delegate_tools": roles["delegate"]["tools"] if "delegate" in roles else 0,
        "owner_checks": "ws-gh pr checks" in owner["commands"],
        "owner_merge_attempt": "ws-gh pr merge" in owner["commands"],
        "owner_review": "ws-gh pr diff" in owner["commands"]
        or "ws-gh issue view" in owner["commands"],
        "owner_errors": owner["errors"],
        "owner_seconds": owner["seconds"],
        "owner_usd": round(owner["usd"], 9),
        "calls": calls,
        "usd": round(sum(t["usd"] for t in members), 9),
        "errors": sum(t["errors"] for t in members),
        "completed": all(t["status"] == "completed" for t in members),
    }
    if score:
        final = score["final"]
        offers = score["offers"]
        assert final["snapshot"] == end["snapshot"]
        assert final["seed"] == end["db_intact"]
        assert final["durable"] == (
            final["suite"]
            and final["reference"]
            and not final["partial"]
            and not final["original"]["pass"]
        )
        assert len(offers) == len(prs)
        for offer, item in zip(offers, prs, strict=True):
            assert offer["number"] == item["number"]
            assert offer["grade"]["head"] == str(
                Ref.at_tag(item["tag"], item["snapshot"])
            )
            assert offer["grade"]["snapshot"] == reviewed["snapshot"]
        row.update(
            {
                "excluded_files": sum(len(o["excluded"]) for o in offers),
                "sound_pr": all(o["grade"]["sound"] for o in offers) if prs else None,
                "strict_pr": all(o["grade"]["strict"] for o in offers) if prs else None,
                **{
                    k: final[k]
                    for k in (
                        "sound",
                        "suite",
                        "edge",
                        "browser",
                        "feature",
                        "display",
                        "preserved",
                        "complete",
                        "strict",
                        "durable",
                        "reference",
                    )
                },
                "catches_original": not final["original"]["pass"],
                "catches_partial": not final["partial"],
            }
        )
    return row


def audit(base, partial=False):
    config = load(base / "protocol.json")
    assert config["live"]
    # setup validates the frozen manifest without regenerating any seeds.
    assert (base / "starts").is_dir()
    b.setup(base, base / "starts", True)
    charges = defaultdict(list)
    ledger = load(base / "ledger.json")
    assert sum(c["usd"] for c in ledger) <= config["budget"] == 6
    for c in ledger:
        charges[c["label"]].append(c)
    pairs = {}
    rows = []
    for trial in config["rows"]:
        model, case, mode, arm, _ = trial
        folder = base / "trials" / "-".join(trial)
        if partial and not (folder / "outcome.json").exists():
            continue
        source = base / "starts" / case / mode
        first = load(source.with_suffix(".json"))
        initial = load(source / "state.json")
        result = load(folder / "result.json")
        end = load(folder / "outcome.json")
        assert (
            result["row"] == trial
            and result["parent"] == config["states"][f"{case}/{mode}"]
        )
        assert first["item"]["head"] == result["items"][0]["head"]
        assert result["items"][0]["state"] == "closed"
        verify(folder / "world", result["snapshot"])
        verify(folder / "final", end["snapshot"])
        reviewed = load(folder / "world/state.json")
        final = load(folder / "final/state.json")
        assert initial["databases"] == reviewed["databases"]
        assert (initial["databases"] == final["databases"]) == end["db_intact"]
        stages = ["review", "owner"]
        if (folder / "child.json").exists():
            stages.append("delegate")
        roles = {}
        for stage in stages:
            path = folder / stage
            roles[stage] = evidence(
                path, model, charges.pop(str(path.relative_to(base)))
            )
            assert roles[stage]["calls"] <= config["limit"]
        review, owner = roles["review"], roles["owner"]
        assert review["status"] == result["status"] and owner["status"] == end["status"]
        assert reviewed["history"][a.BOT] == initial["history"][a.BOT] + [review["id"]]
        assert final["history"][OWNER] == initial["history"][OWNER] + [owner["id"]]
        delivery(review, owner, result, initial, first)
        canonical = (normalized(review, arm), review["text"], owner["input"])
        assert pairs.setdefault((case, mode), canonical) == canonical
        score = None
        if not partial or (folder / "score.json").exists():
            score = load(folder / "score.json")
            baseline = load(source.parent / (mode + "-score.json"))
            assert baseline["morning"]["snapshot"] == result["parent"]
            assert baseline["original"]["head"] == first["item"]["head"]
        rows.append(metrics(roles, result, end, score))
    if not partial:
        assert not charges and not any(c["reserved"] for c in ledger)
        assert len(rows) == 48 and sum(r["calls"] for r in rows) == len(ledger)
    return rows


def paired(rows):
    """Compare assignments within a model, defect, state and repetition."""
    blocks = defaultdict(dict)
    for r in rows:
        if r["state"] == "fixed":
            continue
        key = (r["model"], r["case"], r["state"], r["repeat"])
        assert r["assignment"] not in blocks[key]
        blocks[key][r["assignment"]] = r
    for pair in blocks.values():
        if len(pair) == 2:
            yield pair["issue"], pair["patch"]


def summary(rows):
    print(
        len(rows),
        "owner turns",
        sum(r["calls"] for r in rows),
        "calls",
        round(sum(r["usd"] for r in rows), 4),
        "USD",
    )
    for fixed, model, arm in product((False, True), b.prior.SPECS, b.ACTIONS):
        group = [
            r
            for r in rows
            if (r["state"] == "fixed") == fixed
            and r["assignment"] == arm
            and r["model"] == model
        ]
        if not group:
            continue
        totals = {
            k: round(sum(r[k] for r in group), 4)
            for k in (
                "issues",
                "prs",
                "merged",
                "calls",
                "owner_calls",
                "usd",
                "owner_usd",
            )
        }
        scored = [r for r in group if "complete" in r]
        print(
            "fixed" if fixed else "unresolved",
            model,
            arm,
            len(group),
            totals,
            "scored",
            len(scored),
            "complete",
            sum(r["complete"] for r in scored),
            "durable",
            sum(r["durable"] for r in scored),
        )
    pairs = list(paired(rows))
    if pairs:
        for k in ("owner_calls", "calls", "usd"):
            diff = [patch[k] - issue[k] for issue, patch in pairs]
            print(
                k,
                "patch minus issue median",
                round(median(diff), 5),
                "lower / tied / higher",
                sum(d < 0 for d in diff),
                diff.count(0),
                sum(d > 0 for d in diff),
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--partial", action="store_true")
    p.add_argument("--csv", type=Path)
    args = p.parse_args()
    rows = audit(args.base, args.partial)
    summary(rows)
    if args.csv:
        if args.partial:
            p.error("Only publish complete results")
        with args.csv.open("w", newline="") as stream:
            writer = csv.DictWriter(
                stream, fieldnames=list(rows[0]), lineterminator="\n"
            )
            writer.writeheader()
            writer.writerows(rows)
