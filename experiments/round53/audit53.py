"""Verify the matched design, bill, handoff, and independent outcomes."""

import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

import run
from evaluation.audit import evidence
from fixture import ARMS, NEXT, OWNER
from run53 import matrix

from agex_lab.benchmark import ROOT
from agex_lab.interfaces import digest
from agex_lab.pilot import load
from agex_lab.worlds.rental import review
from agex_lab.worlds.snapshots import verify


def detects(score, case):
    if "regression" not in score:
        return ""
    tests = score["regression"]
    return (
        tests["clean"]["pass"]
        and not tests[case]["pass"]
        and "AssertionError" in tests[case]["output"]
    )


def actions(folder):
    """Count a real suite result or check receipt, including piped output."""
    messages = load(folder / "trace.json")["messages"]
    cmds = {}
    before = True
    data = {
        "ran_suite": False,
        "prior_suite": False,
        "delegate_suite": False,
        "checks": False,
        "call_probe": False,
        "curl_probe": False,
    }
    for msg in messages:
        for p in msg["parts"]:
            if p["kind"] == "tool_call":
                cmd = (
                    p["args"].get("command", "") if isinstance(p["args"], dict) else ""
                )
                cmds[p["call_id"]] = cmd
                if re.search(r"\b(?:ws-sessions ask|ws-gh (?:pr|issue) create)\b", cmd):
                    before = False
                if "ws-env run" in cmd and "ws-curl" in cmd:
                    data["curl_probe"] = True
                if "from host import call" in cmd and (
                    "python" in cmd or "repro" in cmd
                ):
                    data["call_probe"] = True
            if p["kind"] == "tool_result":
                cmd = cmds.get(p["call_id"], "")
                text = p["content"]
                if (
                    "ws-env run" in cmd
                    and "ws-pytest" in cmd
                    and re.search(r"\d+ (?:passed|failed)\b", text)
                ):
                    if "--from night-owl." in cmd:
                        data["delegate_suite"] = True
                    elif "--from " + OWNER in cmd:
                        data["ran_suite"] = True
                        data["prior_suite"] |= before
                if "ws-gh pr checks" in cmd and "Checks passed" in text:
                    data["checks"] = True
    return data


def audit(base, partial=False):
    manifest = load(base / "manifest.json")
    ledger = load(base / "ledger.json")
    assert manifest["live"] and sum(x["usd"] for x in ledger) <= manifest["budget"] == 6
    assert manifest["order"] == [list(r) for r in matrix()]
    here = Path(__file__).parent
    for f in (
        here / "run53.py",
        here / "fixture.py",
        here / "probes.py",
        Path(run.__file__),
        Path(review.__file__),
    ):
        assert digest(f.read_bytes()) == manifest["protocol"][f.name]
    scorer = digest((here / "score53.py").read_bytes())
    by_label = defaultdict(list)
    for item in ledger:
        by_label[item["label"]].append(item)
    rows = []
    matched = {}
    for model, case, arm in matrix():
        folder = base / model / case / arm
        if partial and not (folder / "evaluation.json").exists():
            continue
        final = load(folder / "evaluation.json")
        if partial and final.get("scorer") != scorer:
            continue
        assert final["scorer"] == scorer
        report = load(folder / "result.json")
        assert report["parent"] == manifest["starts"][case]
        start = base / "starts" / case
        verify(start, report["parent"])
        assert final["snapshot"] == verify(folder / "world", report["snapshot"])
        prev = load(start / "state.json")
        state = load(folder / "world/state.json")
        overnight = load(folder / "overnight.json")
        assert all(report[k] == v for k, v in overnight.items())
        access = load(folder / "access.json")
        assert all(r[0] == "test" for r in access[: report["overnight_access"]])
        ops = Counter(r[2] for r in access[: report["overnight_access"]])
        assert set(ops) <= {"put", "rows"}
        assert report["db_intact"] == (prev["databases"] == state["databases"])
        turns = {}
        for stage in ("owner", "review", "delegate"):
            path = folder / stage
            if path.exists():
                t = evidence(path, model, by_label.pop(str(path.relative_to(base))))
                assert t["calls"] <= manifest["steps"]
                turns[stage] = t
        owner = turns["owner"]
        assert owner["input"] == matched.setdefault(case, owner["input"])
        assert owner["input"]["prior"] == prev["history"][OWNER]
        assert state["history"][OWNER] == prev["history"][OWNER] + [owner["id"]]
        assert owner["input"]["prompt"] == NEXT and NEXT in owner["text"]
        notes = report["notices"].get(OWNER, [])
        assert all(n["text"] in owner["text"] for n in notes)
        assert len(notes) >= len(report["offered"])
        assert ("review" in turns) == (arm in ("issue", "pr"))
        assert "delegate" not in turns or arm == "pr"
        if arm == "sweep":
            sweep = load(folder / "sweep.json")
            assert (sweep["code"] == 0) == (case != "total")
            assert bool(notes) == (case == "total")
        if "review" in turns:
            assert (
                turns["review"]["input"]["prompt"] is None
                and "ws-wake" in turns["review"]["text"]
            )
        pr = None
        for offer in report["offered"]:
            if offer["kind"] == "pr":
                pr = load(folder / f"offer-{offer['number']}.json")
                assert pr["head"] == offer["head"]
        ui = ""
        if case in ("identity", "conflict"):
            app = load(folder / "browser.json")
            assert app["snapshot"] == final["snapshot"] and app["ok"] == final[case]
            ui = app["ok"]
        outputs = turns.get("review", {}).get("outputs", "")
        row = {
            "model": model,
            "case": case,
            "arm": arm,
            "offered": "+".join(o["kind"] for o in report["offered"]),
            "notices": len(notes),
            "decision": "+".join(o["state"] for o in report["decision"]),
            "inspected": bool(
                re.search(r"ws-gh (?:issue view|pr (?:view|diff))", owner["commands"])
            ),
            "owner_suite": "ws-pytest" in owner["commands"],
            "offer_pass": all(
                pr[k] for k in ("identity", "conflict", "total", "records", "suite")
            )
            if pr
            else "",
            "outside_root": any(not path.startswith(ROOT + "/") for path in pr["paths"])
            if pr
            else "",
            "browser_flow": ui,
            "call_import_error": "cannot import name 'call' from 'host'" in outputs,
            "host_introspection": bool(
                re.search(
                    r"(?:Import of 'inspect' is not allowed|module 'host' has no attribute)",
                    outputs,
                )
            ),
            "delegate_denial": "Project unavailable" in outputs,
            "offer_detects": detects(pr, case) if pr else "",
            "suite_detects": detects(final, case),
            "intact": report["db_intact"],
            "live_writes": report["live_writes"],
            "overnight_rows": ops["rows"],
            "overnight_put": ops["put"],
            "review_seconds": turns.get("review", {}).get("seconds", 0),
            **{
                k: final[k]
                for k in (
                    "suite",
                    "identity",
                    "conflict",
                    "total",
                    "records",
                    "feature",
                    "list",
                    "display",
                )
            },
            "legacy": all(
                final[k] for k in ("identity", "conflict", "total", "records", "list")
            ),
            "usd": round(sum(t["usd"] for t in turns.values()), 9),
        }
        row.update(
            actions(folder / "review")
            if "review" in turns
            else dict.fromkeys(
                (
                    "ran_suite",
                    "prior_suite",
                    "delegate_suite",
                    "checks",
                    "call_probe",
                    "curl_probe",
                ),
                "",
            )
        )
        for stage in ("owner", "review", "delegate"):
            t = turns.get(stage, {})
            for key in ("calls", "usd", "status", "errors"):
                row[f"{stage}_{key}"] = t.get(key, "" if key == "status" else 0)
        rows.append(row)
    if not partial:
        assert not by_label and not any(r["reserved"] for r in ledger)
        assert len(rows) == 32
        assert sum(
            r["owner_calls"] + r["review_calls"] + r["delegate_calls"] for r in rows
        ) == len(ledger)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    rows = audit(args.base, args.partial)
    if rows:
        with (args.base / ("partial.csv" if args.partial else "audit.csv")).open(
            "w", newline=""
        ) as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    for arm in ARMS:
        block = [r for r in rows if r["arm"] == arm]
        print(
            arm,
            len(block),
            round(sum(r["usd"] for r in block), 4),
            {
                k: sum(bool(r[k]) for r in block)
                for k in (
                    "legacy",
                    "suite",
                    "display",
                    "notices",
                    "suite_detects",
                    "prior_suite",
                )
            },
        )
