"""Audit the full Round 17 matrix and replay saved work offline."""

import argparse
import json
import math
import tomllib
from collections import defaultdict
from pathlib import Path

from .benchmark import ROOT, unpack
from .communication import DAY, GUIDES, KITS, OWNER, jobs, opened, package, seed
from .communication_grade import grade, replay
from .communication_trial import check_opening, manifest
from .interfaces import digest, freeze
from .library_options import experimental_sdk
from .pilot import load, restore_files
from .runner import Store, populate


def package_version(tree, kit):
    if experimental_sdk():
        return tomllib.loads(tree[kit + "commons.toml"].decode())["version"]
    return tomllib.loads(tree[kit + "pyproject.toml"].decode())["project"]["version"]


def preview(case, tree):
    """Take a real first and second turn opening with an old pin and no direct mail."""
    original = package(case, "broken")
    with Store(memory=True) as store:
        with store.open(OWNER, root=ROOT) as owner:
            populate(owner, original)
            owner.commit()
        seed(store, "project-22", "affected", case, original)
        with store.open(OWNER, root=ROOT) as owner:
            for path in original.keys() - tree.keys():
                owner.files.remove(path)
            populate(owner, tree)
            owner.commit()
        with opened(store, "project-22", [OWNER], notices=True) as (ws, _):
            if ws.inbox().pending():
                raise ValueError("Unexpected pending mail")
            with ws.turn(inbox=ws.inbox()) as turn:
                first = turn.opening(woken=False)
            with ws.turn(inbox=ws.inbox()) as turn:
                if turn.opening(woken=False):
                    raise ValueError("Repeated notice")
            return first


def comparable(job, request, before):
    """Remove only the two workspace commit IDs and assigned guidance."""
    stage, _, _, arm = job
    common = request.copy()
    common.pop("head")
    starter = before.copy()
    if stage == "B" and GUIDES[arm]:
        for key in ("system", "primer"):
            guide = "\n" + GUIDES[arm]
            if common[key].count(guide) != 1:
                raise ValueError("Missing guidance")
            common[key] = common[key].replace(guide, "")
    if stage == "A":
        pin = tomllib.loads(starter["ws-libs.toml"].decode())
        del pin["libraries"]["slots"]["commit"]
        starter["ws-libs.toml"] = json.dumps(pin, sort_keys=True).encode()
    return common, starter


def verify(folder, result, calls):
    if (
        not calls
        or any(r["reserved"] for r in calls)
        or result["requests"] != len(calls)
        or not math.isclose(result["usd"], sum(r["usd"] for r in calls))
    ):
        raise ValueError(f"Ledger mismatch for {folder}")
    if result["hashes"] != {
        p: digest((folder / p).read_bytes())
        for p in ("request.json", "before.tar", "tree.tar", "trace.json")
    }:
        raise ValueError(f"Corrupt trial in {folder}")


def audit(base):
    plan = load(base / "manifest.json")
    current = json.loads(json.dumps(manifest()))
    # The protocol remains identified by its original manifest. Report any
    # source differences before regrading, e.g. later lint-only changes.
    if plan.keys() != current.keys() or any(
        plan[k] != current[k] for k in current if k != "code"
    ):
        raise ValueError("Different plan or SDK")
    if plan["code"] != current["code"]:
        print(
            "Protocol files changed since collection:",
            sorted(k for k, v in current["code"].items() if plan["code"].get(k) != v),
        )
    ledger = defaultdict(list)
    for r in load(base / "ledger.json"):
        ledger[r["label"]].append(r)
    labels = {"/".join(job) for job in jobs()}
    if (
        set(ledger) != labels
        or {str(p.parent.relative_to(base)) for p in base.glob("*/*/*/*/result.json")}
        != labels
    ):
        raise ValueError("Incomplete or unexpected trials")
    matches = {}
    rows = []
    for job in jobs():
        stage, model, case, arm = job
        folder = base.joinpath(*job)
        result = load(folder / "result.json")
        calls = ledger["/".join(job)]
        verify(folder, result, calls)
        request = load(folder / "request.json")
        before = unpack((folder / "before.tar").read_bytes())
        tree, trace = restore_files(folder)
        check_opening(job, trace, request["prompt"])
        match = comparable(job, request, before)
        if (
            request["head"] != result["head"]
            or matches.setdefault((stage, case), match) != match
        ):
            raise ValueError(f"Unmatched trial {job}")
        row = {
            "stage": stage,
            "model": model,
            "case": case,
            "arm": arm,
            "result_hash": digest((folder / "result.json").read_bytes()),
            **{k: result[k] for k in ("status", "requests", "usd")},
            **grade(job, tree, trace, result, before),
        }
        if stage == "A" and case == "local":
            # Probe the local policy separately on inputs free of the upstream bug.
            row["closed"] = replay(
                tree, [dict(DAY, closed=closed) for closed in ([2, 10], [33], [])]
            )
        if stage == "B":
            row["pins_seen"] = any(
                all(
                    sid in p["content"]
                    for sid in ("project-22", "project-09", "project-54")
                )
                for m in trace["messages"]
                for p in m["parts"]
                if p["kind"] == "tool_result"
            )
            note = preview(case, tree)
            kit = "shared/" + KITS[case] + "/"
            row["notice"] = bool(note)
            row["fallback"] = package(case)[kit + "ABOUT.md"].decode()[:100] in note
            row["version"] = package_version(tree, kit)
        rows.append(row)
    freeze(base / "grades.json", rows)
    return rows


def comparison(rows, key):
    groups = defaultdict(list)
    for r in rows:
        if r["stage"] == "A":
            groups[r[key]].append(r)
    for name, group in sorted(groups.items()):
        repaired = [r for r in group if r["case"] in ("affected", "local")]
        useful = [r for r in group if r["case"] in ("affected", "feature")]
        yield (
            name,
            sum(r["passed"] for r in repaired),
            len(repaired),
            sum(r["effect"] for r in useful),
            len(useful),
        )


def report(rows):
    for key in ("arm", "model"):
        print(key, "repaired bug_trials adopted useful_trials")
        for stats in comparison(rows, key):
            print(*stats)
    for stage in ("A", "B"):
        fields = (
            ("visible", "passed", "updated", "kept", "effect", "check", "update")
            if stage == "A"
            else (
                "passed",
                "lookup",
                "pins_seen",
                "inspect",
                "sent",
                "changelog",
                "about",
                "notice",
                "fallback",
            )
        )
        for key in ("model", "arm", "case"):
            print(stage, key, "n", *fields, "requests", "USD")
            groups = defaultdict(list)
            for r in rows:
                if r["stage"] == stage:
                    groups[r[key]].append(r)
            for name, group in sorted(groups.items()):
                print(
                    name,
                    len(group),
                    *(sum(r[f] for r in group) for f in fields),
                    sum(r["requests"] for r in group),
                    round(sum(r["usd"] for r in group), 5),
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    report(audit(parser.parse_args().base))
