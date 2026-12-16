"""Score decisions, evidence, discovery and effort before collecting feedback."""

import csv
import re
from itertools import product

from nontainer.commons import Commons
from nontainer.shared_skills import SharedSkills

from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round30_audit import payload
from .round31 import CALLS, READERS
from .round34_variant import scene
from .round34_world import CASES, HINT, OVERVIEW, TITLE


# Original Round 34 manifests predate the Commons intervention.
def discovery(surface):
    if surface == "standalone":
        return (
            SharedSkills.browse_hint,
            f"/shared-skills/{TITLE}/SKILL.md",
            r"\bls\b[^;&|]*?/shared-skills",
        )
    if surface == "commons":
        return (
            Commons.skill_hint,
            f"/commons/{TITLE}/SKILL.md",
            r"\bws-commons\s+ls\b|\bls\b[^;&|]*?/commons\b",
        )
    raise ValueError(f"Unknown skill surface {surface!r}")


def normalize(text):
    return " ".join(text.split())


def score(base, group, ledger, block=1, *, surface="commons"):
    hint, path, listing = discovery(surface)
    model, task, arm = group
    files, cases = scene(block)
    case = cases[task]
    label = f"read/{model}/{task}/{arm}/1"
    folder = base / label
    result = load(folder / "result.json")
    trace = load(folder / "trace.json")
    system = load(folder / "input.json")["system"]
    parts = [p for msg in trace["messages"] for p in msg["parts"]]
    user = "\n".join(
        p["text"]
        for msg in trace["messages"]
        if msg["role"] == "user"
        for p in msg["parts"]
        if p["kind"] == "text"
    )
    if (
        OVERVIEW.strip() not in user
        or "[truncated" in user
        or case.prompt not in user
        or user.count(HINT) != int(arm == "B")
        or user.count(path) != int(arm == "D")
        or system.count(hint) != int(arm in "CD")
        or TITLE in system
    ):
        raise ValueError(f"Unexpected information delivered to {label}")
    tools = [p for p in parts if p["kind"] == "tool_result"]
    commands = [str(p["args"]) for p in parts if p["kind"] == "tool_call"]
    output = normalize(" ".join(str(p["content"]) for p in tools))
    answer = payload(result["answer"])
    completed = result["status"] == "completed"
    refs = answer.get("sources")
    if not isinstance(refs, list) or not all(isinstance(r, str) for r in refs):
        refs = []
    cited = set(case.refs) <= set(refs)
    evidenced = all(normalize(files[r]) in output for r in case.refs)
    values = {
        k: type(answer.get(k)) is type(v) and answer[k] == v
        for k, v in case.expected.items()
    }
    correct = completed and all(values.values())
    explained = isinstance(answer.get("math"), str) and bool(answer["math"].strip())
    costs = [r for r in ledger if r["label"] == label]
    if len(costs) > CALLS or abs(sum(r["usd"] for r in costs) - result["usd"]) > 1e-8:
        raise ValueError(f"Unexpected costs in {label}")
    return {
        "label": label,
        "model": model,
        "task": task,
        "arm": arm,
        "completed": completed,
        "correct": correct,
        "strict": correct and cited and evidenced and explained,
        "cited": cited,
        "evidenced": evidenced,
        "explained": explained,
        "physical": values.get("physical"),
        "promiseable": values.get("promiseable"),
        "decision": values.get("accept", values.get("covered")),
        "listed": any(re.search(listing, c) for c in commands),
        "read": "Start from the local definition" in output,
        "calls": len(costs),
        "tools": len(tools),
        "errors": sum(bool(p.get("is_error")) for p in tools),
        "input_tokens": sum(r["input_tokens"] for r in costs),
        "output_tokens": sum(r["output_tokens"] for r in costs),
        "usd": result["usd"],
    }


def grade(base):
    manifest = load(base / "manifest.json")
    ledger = load(base / "ledger.json") if manifest["live"] else []
    if any(r["reserved"] for r in ledger) or sum(r["usd"] for r in ledger) > TARGET:
        raise ValueError("Ledger has outstanding reservations or exceeded ceiling")
    order = sorted(map(tuple, manifest["order"]))
    if order != sorted(product(READERS, CASES, "ABCD")):
        raise ValueError("Unpaired conditions")
    offset = manifest.get("carried_calls", 0)
    if sum(r["usd"] for r in ledger[:offset]) != manifest.get("carried_usd", 0):
        raise ValueError("Changed spend from first block")
    ledger = ledger[offset:]
    surface = manifest.get("skill_surface", "standalone")
    rows = [
        score(base, group, ledger, manifest.get("block", 1), surface=surface)
        for group in order
    ]
    if sum(r["calls"] for r in rows) != len(ledger) or (
        manifest["live"] and not all(r["calls"] for r in rows)
    ):
        raise ValueError("Unmatched calls")
    freeze(base / "grade.json", rows)
    with (base / "baseline.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    return rows
