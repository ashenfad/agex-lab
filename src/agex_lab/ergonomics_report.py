"""Audit the two matched rounds, including errors hidden by later commands."""

import argparse
from collections import Counter
from pathlib import Path

from .ergonomics import EXTRA, SPECS, matched, sdk
from .integration_report import audit
from .interfaces import digest
from .pilot import load


def signals(trace):
    parts = [p for m in trace["messages"] for p in m["parts"]]
    results = [p["content"] for p in parts if p["kind"] == "tool_result"]
    commands = [
        p["args"].get("command", "")
        for p in parts
        if p["kind"] == "tool_call" and p["name"] == "terminal"
    ]
    return Counter(
        parse_error=any("parse error:" in s for s in results),
        prune_error=any("unknown predicate: -prune" in s for s in results),
        module_error=any(
            "Attribute '__file__' is not accessible" in s for s in results
        ),
        runpy_error=any("Import of 'runpy' is not allowed" in s for s in results),
        truncated=any("[output truncated]" in s for s in results),
        jsonl=any("ws-commons" in s and "--jsonl" in s for s in commands),
        script=any("python solve.py" in s or "python3 solve.py" in s for s in commands),
    )


def check(root, stage, job):
    folder = root / stage / Path(*job)
    request = load(folder / "request.json")
    metrics = audit(root, stage, job)
    metrics.update(signals(load(folder / "trace.json")))
    return request, metrics


def compare(guided, spot, base):
    manifest = load(base / "manifest.json")
    if manifest["study"] != "ergonomics" or manifest["models"] != SPECS:
        raise ValueError("Expected Round 7 runs")
    for name, current in sdk().items():
        if manifest["sdk"][name] != current:
            print(
                f"Verify the source change in {name} before interpreting these results."
            )
    parents = load(base / "parents.json")
    for stage in ("find", "install", "update"):
        before, after = Counter(), Counter()
        for job in matched(stage):
            if stage == "update":
                hashes = [
                    digest((base / "install" / Path(*job) / f).read_bytes())
                    for f in ("trace.json", "tree.tar")
                ]
                if hashes != parents["/".join(job)]:
                    raise ValueError(f"Changed update parent for {job}")
            source = spot if job[0] in EXTRA else guided
            old, left = check(source, stage, job)
            new, right = check(base, stage, job)
            if new != {**old, "primer": new["primer"]}:
                raise ValueError(f"Changed request for {stage}/{job}")
            before.update(left)
            after.update(right)
            if not right["passed"] or not right["completed"]:
                print(
                    stage,
                    job,
                    "passed",
                    right["passed"],
                    "completed",
                    right["completed"],
                )
        for label, data in [("Round 6", before), ("Round 7", after)]:
            data["usd"] = round(data["usd"], 5)
            print(stage, label, dict(data))
    ledger = load(base / "ledger.json")
    if any(c["reserved"] for c in ledger):
        raise ValueError("Missing usage")
    print(f"{len(ledger)} calls, estimated USD {sum(c['usd'] for c in ledger):.5f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guided", type=Path)
    parser.add_argument("spot", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compare(args.guided, args.spot, args.output)
