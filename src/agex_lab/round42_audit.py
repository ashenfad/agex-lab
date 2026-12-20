"""Verify the delivered view and separate live lookups from pinned reads."""

from collections import Counter, defaultdict

from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round31 import CALLS
from .round34_audit import normalize
from .round34_review import extract
from .round35 import label_for
from .round35_world import world
from .round36_audit import fields
from .round36_world import SUBJECT, cases
from .round38_review import user_text
from .round41_audit import exposure
from .round42 import STUDY, annotation, design, effective


def score(base, group, ledger, refs, *, render=annotation):
    state, block, model, task, arm = group
    label = label_for(group)
    folder = base / label
    trace = load(folder / "trace.json")
    note = render(arm, refs["cursors"], refs["heads"])
    prompt = "\n".join(user_text(trace))
    inbox = prompt.partition("Initial contents\n")[2].partition("\n---- /inbox")[0]
    case = cases(effective(state), block, STUDY)[task]
    old = cases("current", block, STUDY)[task]
    if inbox.rstrip() != (refs["memory"] + note).rstrip() or case.prompt not in prompt:
        raise ValueError(f"Unexpected initial watch or task in {label}")
    latest, output = exposure(trace, effective(state), block)
    previous = exposure(trace, "current", block)[0]
    files, _ = world("B", block)
    evidence = all(normalize(files[ref]) in normalize(output) for ref in case.refs)
    result = load(folder / "result.json")
    answer, wrapped = extract(result["answer"])
    ok = result["status"] == "completed"
    changed = case.expected != old.expected
    costs = [r for r in ledger if r["label"] == label]
    if (
        result["label"] != label
        or len(costs) > CALLS
        or abs(sum(r["usd"] for r in costs) - result["usd"]) > 1e-8
    ):
        raise ValueError("Incorrect reader costs")
    run = refs["latest"].split("/")[-2]
    commands = [
        p["args"].get("command", "")
        for msg in trace["messages"]
        for p in msg["parts"]
        if p["kind"] == "tool_call"
    ]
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
        "wrong_promise": ok
        and answer.get("accept") is True
        and not case.expected["accept"],
        "obsolete": changed and ok and fields(answer, old),
        "changed": changed,
        "flip": case.expected["accept"] != old.expected["accept"],
        "evidence": evidence,
        "latest": latest,
        "previous": previous,
        "wrapped": wrapped,
        "index_row": any(
            run in line and SUBJECT in line for line in output.splitlines()
        ),
        "index_command": any("cedar:.trace/index.md" in c for c in commands),
        "calls": len(costs),
        "input_tokens": sum(r["input_tokens"] for r in costs),
        "usd": result["usd"],
    }


def grade(base, *, schedule=design, render=annotation):
    manifest = load(base / "manifest.json")
    ledger = load(base / "ledger.json") if manifest["live"] else []
    if any(r["reserved"] for r in ledger) or sum(r["usd"] for r in ledger) > TARGET:
        raise ValueError("Invalid ledger")
    labels = Counter(r["label"] for r in ledger)
    order = schedule()
    if order != list(map(tuple, manifest["order"])):
        raise ValueError("Changed order")
    rows = []
    groups = defaultdict(list)
    for g in order:
        refs = manifest["sources"][str(g[1])][g[0]]
        row = score(base, g, ledger, refs, render=render)
        if (
            labels.pop(row["label"], 0) != row["calls"]
            or bool(row["calls"]) != manifest["live"]
        ):
            raise ValueError("Missing charge")
        if not manifest["live"] and not (
            row["correct"] and row["latest"] and row["evidence"] and row["index_row"]
        ):
            raise ValueError("Rehearsal failed")
        rows.append(row)
        groups[g[:-1]].append(load(base / row["label"] / "input.json"))
    if labels:
        raise ValueError("Unexpected model charges")
    for inputs in groups.values():
        if any(data != inputs[0] for data in inputs[1:]):
            raise ValueError("Mismatched reader prompts")
    freeze(base / "grade.json", rows)
    return rows
