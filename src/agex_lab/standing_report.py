"""Check paired trial integrity, run offline replays and count discordant pairs."""

import argparse
import json
import random
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

from .benchmark import unpack
from .communication import KITS, OWNER
from .communication_report import verify
from .discovery import revision
from .evolution_report import subtree
from .interfaces import digest, freeze
from .pilot import load, restore_files
from .standing import ARMS, PROMPTS, ROLES, check_opening, history, jobs, sources
from .standing_grade import grade, replay
from .standing_trial import manifest


def stress(kind, role):
    """Extra deterministic inputs for sensitivity analysis, separate from frozen scores."""
    rng = random.Random(180018)
    rows = []

    def intervals():
        return [[n, n + rng.randint(1, 14)] for n in rng.sample(range(25), 2)]

    for _ in range(40):
        if kind == "calendar":
            day = {
                "busy": intervals(),
                "recurring": intervals(),
                "openings": [] if role == "unaffected" else intervals(),
                "starts": rng.sample(range(32), 12),
                "length": rng.randint(1, 6),
            }
            if role == "local":
                day["closed"] = day["starts"][:4]
            rows.append(day)
        else:
            weights = rng.choices(range(1, 5), k=rng.randint(1, 7))
            total = rng.randint(0, 100)
            bill = {
                "weights": weights,
                "total": total * sum(weights) if role == "unaffected" else total,
            }
            if role == "local":
                bill["tip"] = rng.randint(0, 10)
            rows.append(bill)
    return rows


def normalized(job, request, before, note):
    kind, _, _, role, arm = job
    if (
        request["history"] != history(kind, role, arm)
        or request["prompt"] != PROMPTS[kind]
    ):
        raise ValueError(f"Unexpected history for {job}")
    common = {k: v for k, v in request.items() if k not in ("history", "head")}
    starter = before.copy()
    pin = tomllib.loads(starter.pop("ws-libs.toml").decode())["libraries"][KITS[kind]]
    del pin["commit"]
    return common, starter, pin, note


def provenance(name, before, tree, source, head):
    """Local edits and upstream version moves are separate decisions."""
    lock = "ws-libs.toml"
    prefix = "vendor/" + name
    if tree.get(lock) == before[lock]:
        return (
            "unchanged"
            if subtree(tree, prefix) == subtree(before, prefix)
            else "patched"
        )
    try:
        pin = tomllib.loads(tree[lock].decode())["libraries"][name]
        folder = "shared/" + name
        if (
            pin["commit"] == head
            and pin["source"] == OWNER + ":" + folder
            and pin["revision"] == revision(subtree(source, folder))
        ):
            return (
                "updated"
                if revision(subtree(tree, prefix)) == pin["revision"]
                else "updated+patched"
            )
    except (KeyError, TypeError, ValueError):
        return "invalid"
    return "other"


def score(job, source, folder, calls):
    kind, model, author, role, arm = job
    request = load(folder / "request.json")
    result = load(folder / "result.json")
    verify(folder, result, calls)
    if result["head"] != request["head"]:
        raise ValueError("Mismatched commit")
    tree, trace = restore_files(folder)
    before = unpack((folder / "before.tar").read_bytes())
    note = check_opening(trace, source, kind)
    parts = [p for m in trace["messages"] for p in m["parts"]]
    row = {
        "kind": kind,
        "model": model,
        "author": author,
        "role": role,
        "arm": arm,
        "id": digest("/".join(job).encode())[:8],
        "result_hash": digest((folder / "result.json").read_bytes()),
        **{k: result[k] for k in ("status", "requests", "usd")},
        **grade(job, source, before, tree, result),
        "provenance": provenance(KITS[kind], before, tree, source, result["head"]),
        "extra": replay(tree, kind, stress(kind, role)),
        "refusal": any(
            "Refusing to overwrite" in str(p.get("content", ""))
            for p in parts
            if p["kind"] == "tool_result"
        ),
        "notes": sum(len(v) for v in result["notes"].values()),
    }
    return row, normalized(job, request, before, note)


def audit(parent, base):
    trees = sources(parent)
    if load(base / "manifest.json") != json.loads(json.dumps(manifest(trees))):
        raise ValueError("Run manifest differs from the current protocol or parents")
    ledger = defaultdict(list)
    for r in load(base / "ledger.json"):
        ledger[r["label"]].append(r)
    keys = {"/".join(job) for job in jobs()}
    folders = {
        str(p.parent.relative_to(base)) for p in base.glob("*/*/*/*/*/result.json")
    }
    if set(ledger) != keys or folders != keys:
        raise ValueError("Incomplete run or unexpected jobs")
    matched = {}
    rows = []
    for job in jobs():
        kind, _, author, role, _ = job
        row, common = score(
            job, trees[kind, author], base.joinpath(*job), ledger["/".join(job)]
        )
        if matched.setdefault((kind, author, role), common) != common:
            raise ValueError(f"Different starter state or notice in {job}")
        rows.append(row)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Review keys collided")
    freeze(base / "grades.json", rows)
    return rows


def paired(rows, metric):
    arms = defaultdict(dict)
    for r in rows:
        key = tuple(r[k] for k in ("kind", "model", "author", "role"))
        if r["arm"] in arms[key]:
            raise ValueError("Duplicate member")
        arms[key][r["arm"]] = r[metric]
    if any(set(v) != set(ARMS) for v in arms.values()):
        raise ValueError("Incomplete pair")
    changes = Counter(tuple(v[a] for a in ARMS) for v in arms.values())
    return (changes[False, True], changes[True, False])


def report(rows):
    fields = (
        "visible",
        "passed",
        "adopted",
        "edit_effect",
        "updated",
        "kept",
        "extra",
        "refusal",
        "requests",
    )
    for role in ROLES:
        subset = [r for r in rows if r["role"] == role]
        print(role, "n", *fields, "USD")
        for arm in ARMS:
            group = [r for r in subset if r["arm"] == arm]
            print(
                arm,
                len(group),
                *(sum(r[k] for r in group) for k in fields),
                round(sum(r["usd"] for r in group), 5),
            )
        print(
            "gained/lost",
            paired(subset, "passed"),
            "new/lost pins",
            paired(subset, "updated"),
        )
    for key in ("kind", "model", "author"):
        print(key, "affected + local, passed by arm, gained/lost")
        for name in sorted({r[key] for r in rows}):
            group = [r for r in rows if r[key] == name and r["role"] != "unaffected"]
            print(
                name,
                *(sum(r["passed"] for r in group if r["arm"] == arm) for arm in ARMS),
                paired(group, "passed"),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    report(audit(args.parent, args.base))
