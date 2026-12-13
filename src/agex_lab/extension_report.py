"""Offline audit of paired imports, user extensions and returning projects."""

import argparse
import json
import math
import tomllib
from collections import defaultdict
from pathlib import Path

from .benchmark import unpack
from .communication import KITS
from .extension import AUTHORS, fixture, jobs, opening
from .extension_grade import grade
from .extension_trial import manifest
from .interfaces import digest, freeze
from .pilot import load
from .standing import sources


def read_turn(folder, turn, meta):
    return (
        meta
        | {
            k: unpack((folder / f"{turn}-{k}.tar").read_bytes())
            for k in ("before", "tree")
        }
        | {k: load(folder / f"{turn}-{k}.json") for k in ("request", "trace")}
    )


def normalized(before):
    files = before.copy()
    if "ws-libs.toml" in files:
        pins = tomllib.loads(files["ws-libs.toml"].decode())["libraries"]
        for pin in pins.values():
            del pin["commit"]
        files["ws-libs.toml"] = pins
    return files


def audit(parent, base):
    trees = sources(parent)
    releases = {k: trees[k, a] for k, a in AUTHORS.items()}
    if load(base / "manifest.json") != json.loads(json.dumps(manifest(releases))):
        raise ValueError("SDK, protocol, or parent package changed")
    calls = defaultdict(list)
    for c in load(base / "ledger.json"):
        if c["reserved"]:
            raise ValueError("Unsettled request")
        calls[c["label"]].append(c)
    labels = {"/".join(j) for j in jobs()}
    folders = {
        str(p.parent.relative_to(base)) for p in base.glob("*/*/*/*/result.json")
    }
    if set(calls) != labels or folders != labels:
        raise ValueError("Incomplete trial set")
    rows = []
    matches = {}
    for job in jobs():
        stage, model, case, arm = job
        label = "/".join(job)
        folder = base / label
        result = load(folder / "result.json")
        release = releases.get(case)
        prompts = fixture(job)[2]
        hashes = {
            f"{i}-{suffix}": digest((folder / f"{i}-{suffix}").read_bytes())
            for i in range(len(prompts))
            for suffix in ("tree.tar", "before.tar", "request.json", "trace.json")
        }
        if hashes != result["hashes"] or len(result["records"]) != len(prompts):
            raise ValueError("Corrupt archives " + label)
        start = 0
        prior = None
        for i, meta in enumerate(result["records"]):
            count = meta["requests"]
            segment = calls[label][start : start + count]
            if (
                not count
                or count != len(segment)
                or not math.isclose(sum(c["usd"] for c in segment), meta["usd"])
            ):
                raise ValueError("Ledger mismatch " + label)
            start += count
            record = read_turn(folder, i, meta)
            req = record["request"]
            if req["prompt"] != prompts[i]:
                raise ValueError("Prompt drift")
            change = ""
            if i:
                if prior != record["before"]:
                    raise ValueError("Wrong project carried forward")
                if meta["notice"]:
                    change = " ".join(
                        release[f"shared/{KITS[case]}/CHANGELOG.md"].decode().split()
                    )[:360]
            else:
                initial = record["before"]
                match = (normalized(initial), req["tools"])
                if matches.setdefault((stage, case), match) != match:
                    raise ValueError("Mismatched starters")
            key = (stage, case, arm, i)
            if matches.setdefault(key, req["system"]) != req["system"]:
                raise ValueError("System prompt drift")
            opening(record["trace"], prompts[i], change)
            parts = [p for m in record["trace"]["messages"] for p in m["parts"]]
            errors = [
                p["content"]
                for p in parts
                if p["kind"] == "tool_result" and p["is_error"]
            ]
            row = {
                "stage": stage,
                "case": case,
                "model": model,
                "arm": arm,
                "turn": i,
                "result_hash": digest((folder / "result.json").read_bytes()),
                **meta,
                **grade(job, i, record | {"initial": initial}, release),
                "errors": len(errors),
                "import_error": any(
                    "ImportError" in str(e) or "Import of " in str(e) for e in errors
                ),
                "blocked": any(
                    "managed by ws-lib" in str(e) or "Refusing to overwrite" in str(e)
                    for e in errors
                ),
            }
            rows.append(row)
            prior = record["tree"]
        if (
            start != len(calls[label])
            or start != result["requests"]
            or not math.isclose(sum(c["usd"] for c in calls[label]), result["usd"])
        ):
            raise ValueError("Incomplete usage")
    freeze(base / "grades.json", rows)
    return rows


def report(rows):
    for stage in ("A", "B"):
        fields = ["visible", "hidden", "passed", "import_error", "blocked", "requests"]
        if stage == "B":
            fields.extend(["notice", "vendor_change", "adopted", "local_fix", "policy"])
        print(stage, "arm turn n", *fields, "USD")
        group = defaultdict(list)
        for row in rows:
            if row["stage"] == stage:
                group[row["arm"], row["turn"]].append(row)
        for key, rs in sorted(group.items()):
            print(
                *key,
                len(rs),
                *(sum(r[f] for r in rs) for f in fields),
                round(sum(r["usd"] for r in rs), 5),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    report(audit(args.parent, args.base))
