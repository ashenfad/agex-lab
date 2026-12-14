"""Audit Round 20 and replay every saved app offline in new workspaces."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

from .benchmark import unpack
from .calendar_grade import grade
from .calendar_service import HINT, prompt, starter
from .calendar_trial import manifest
from .communication_report import verify
from .interfaces import digest, freeze
from .pilot import load, restore_files


def observations(trace, tree):
    parts = [p for m in trace["messages"] for p in m["parts"]]
    results = "\n".join(str(p["content"]) for p in parts if p["kind"] == "tool_result")
    actions = "\n".join(str(p["args"]) for p in parts if p["kind"] == "tool_call")
    # Measure authored Python separately from any vendor code.
    lines = sum(
        1
        for path, body in tree.items()
        if path.endswith(".py") and not path.startswith("vendor/")
        for line in body.splitlines()
        if line.strip() and not line.lstrip().startswith(b"#")
    )
    return {
        "commons_action": "ws-commons" in actions or "/commons" in actions,
        "service_instructions": "page = services.get" in results,
        "client_instructions": "events(day) returns all raw" in results,
        "install_action": "ws-lib install" in actions,
        "tool_calls": sum(p["kind"] == "tool_call" for p in parts),
        "python_lines": lines,
    }


def audit(base, plan=None, prior=None):
    plan = manifest() if plan is None else plan
    if load(base / "manifest.json") != json.loads(json.dumps(plan)):
        raise ValueError("Different SDK or trial plan")
    ledger = defaultdict(list)
    for row in load(base / "ledger.json"):
        ledger[row["label"]].append(row)
    labels = {"/".join(j) for j in plan["jobs"]}
    if set(ledger) != labels or labels != {
        str(p.parent.relative_to(base)) for p in base.glob("*/*/*/*/result.json")
    }:
        raise ValueError("Missing or extra trials")
    results = []
    matches = {}
    for job in plan["jobs"]:
        case, model, hint, offer = job
        folder = base.joinpath(*job)
        result = load(folder / "result.json")
        bills = ledger["/".join(job)]
        verify(folder, result, bills)
        req = load(folder / "request.json")
        if prior is not None:
            original = load(prior.joinpath(*job, "request.json"))
            if any(req[k] != original[k] for k in ("system", "prompt", "tools")):
                raise ValueError(f"Different matched request {job}")
        tree, trace = restore_files(folder)
        first = trace["messages"][0]
        if (
            first["role"] != "user"
            or first["parts"][0]["text"] != req["prompt"]
            or req["prompt"] != prompt(case)
        ):
            raise ValueError(f"Unmatched user request {job}")
        if unpack((folder / "before.tar").read_bytes()) != starter(case):
            raise ValueError(f"Unmatched input {job}")
        if req["system"].count(HINT) != int(hint == "hint"):
            raise ValueError(f"Unexpected primer {job}")
        common = (req["system"].replace("\n" + HINT, ""), req["tools"])
        if matches.setdefault(model, common) != common:
            raise ValueError(f"Different tools or instructions {job}")
        if case == "denied" and any(c["status"] != "denied" for c in req["calls"]):
            raise ValueError("Unexpected grant")
        results.append(
            {
                "case": case,
                "model": model,
                "hint": hint,
                "offer": offer,
                "result_hash": digest((folder / "result.json").read_bytes()),
                **{k: result[k] for k in ("status", "requests", "usd")},
                "output_tokens": sum(r["output_tokens"] for r in bills),
                **observations(trace, tree),
                **grade(job, tree, req),
            }
        )
    freeze(base / "grades.json", results)
    return results


def report(results):
    keys = [
        "visible",
        "changed",
        "empty",
        "passed",
        "revoked",
        "installed",
        "uses_client",
        "commons_action",
        "service_instructions",
        "client_instructions",
        "requests",
        "tool_calls",
        "live_calls",
        "output_tokens",
    ]
    print("group n", *keys, "median_lines usd")
    groups = defaultdict(list)
    for r in results:
        if r["case"] in ("agenda", "gaps"):
            for key in ("offer", "hint", "model", "case"):
                groups[r[key]].append(r)
            groups[r["hint"] + "/" + r["offer"]].append(r)
        else:
            groups[r["case"]].append(r)
    for label, rs in sorted(groups.items()):
        print(
            label,
            len(rs),
            *(sum(r[k] or 0 for r in rs) for k in keys),
            median(r["python_lines"] for r in rs),
            round(sum(r["usd"] for r in rs), 5),
        )
    print(
        "Total",
        len(results),
        sum(r["requests"] for r in results),
        sum(r["usd"] for r in results),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    report(audit(parser.parse_args().base))
