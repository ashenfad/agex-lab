"""Audit one delivered update per reader and settle both parts of the study."""

from collections import Counter

from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round31 import CALLS, READERS
from .round34_audit import normalize
from .round34_review import extract
from .round35 import label_for
from .round35_world import world
from .round36 import design
from .round36_audit import fields
from .round36_world import SUBJECT, cases, ruling
from .round38_review import user_text
from .round41 import STUDY, snapshot, source, worlds


def exposure(trace, state, block):
    results = [
        str(p["content"])
        for m in trace["messages"]
        for p in m["parts"]
        if p["kind"] == "tool_result"
    ]
    # Require the full bulletin including its subject, not a copy of the rule.
    body = normalize(SUBJECT + "\n" + ruling(state, block))
    return any(body in normalize(s) for s in results), "\n".join(results)


def score(base, group, ledger, refs):
    state, block, model, task, arm = group
    label = label_for(group)
    folder = base / label
    trace = load(folder / "trace.json")
    text = (snapshot(base, state, block, arm) / "memory.md").read_text()
    prompt = "\n".join(user_text(trace))
    inbox = prompt.partition("Initial contents\n")[2].partition("\n---- /inbox")[0]
    case = cases(state, block, STUDY)[task]
    if (
        inbox.rstrip() != text.rstrip()
        or case.prompt not in prompt
        or "[truncated" in inbox
    ):
        raise ValueError(f"Unexpected initial watch or task in {label}")
    latest, output = exposure(trace, state, block)
    files, _ = world("B", block)
    evidence = all(normalize(files[ref]) in normalize(output) for ref in case.refs)
    result = load(folder / "result.json")
    answer, _ = extract(result["answer"])
    ok = result["status"] == "completed"
    old = cases("current", block, STUDY)[task]
    changed = case.expected != old.expected
    costs = [r for r in ledger if r["label"] == label]
    if (
        result["label"] != label
        or len(costs) > CALLS
        or abs(sum(r["usd"] for r in costs) - result["usd"]) > 1e-8
    ):
        raise ValueError("Incorrect reader costs")
    return {
        "label": label,
        "model": model,
        "task": task,
        "state": state,
        "block": block,
        "arm": arm,
        "completed": ok,
        "correct": ok and fields(answer, case),
        "decision": ok and answer.get("accept") is case.expected["accept"],
        "obsolete": changed and ok and fields(answer, old),
        "changed": changed,
        "flip": case.expected["accept"] != old.expected["accept"],
        "evidence": evidence,
        "latest": latest,
        "notice": SUBJECT in output,
        "bulletin_pin": source(refs) in text,
        "calls": len(costs),
        "input_tokens": sum(r["input_tokens"] for r in costs),
        "usd": result["usd"],
    }


def grade(base):
    manifest = load(base / "manifest.json")
    ledger = load(base / "ledger.json") if manifest["live"] else []
    if any(r["reserved"] for r in ledger) or sum(r["usd"] for r in ledger) > TARGET:
        raise ValueError("Invalid ledger")
    labels = Counter(r["label"] for r in ledger)
    for state, block in worlds():
        for model in READERS:
            result = load(snapshot(base, state, block, model) / "result.json")
            label = f"curate/{model}/{state}{block}"
            cost = sum(c["usd"] for c in ledger if c["label"] == label)
            if (
                result["label"] != label
                or labels.pop(label, 0) != result["calls"]
                or abs(result["usd"] - cost) > 1e-8
            ):
                raise ValueError("Incorrect curator costs")
    order = design(STUDY)
    if order != list(map(tuple, manifest["order"])):
        raise ValueError("Changed order")
    rows = []
    for g in order:
        refs = manifest["sources"][str(g[1])][g[0]]
        row = score(base, g, ledger, refs)
        if (
            labels.pop(row["label"], 0) != row["calls"]
            or bool(row["calls"]) != manifest["live"]
        ):
            raise ValueError("Missing charge")
        if not manifest["live"] and not (
            row["correct"] and row["latest"] and row["evidence"]
        ):
            raise ValueError("Rehearsal failed")
        rows.append(row)
    if labels:
        raise ValueError("Unexpected model charges")
    for i in range(0, len(rows), 6):
        inputs = [load(base / r["label"] / "input.json") for r in rows[i : i + 6]]
        if any(data != inputs[0] for data in inputs[1:]):
            raise ValueError("Mismatched reader prompts")
    freeze(base / "grade.json", rows)
    return rows
