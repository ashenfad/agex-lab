"""Observe information delivered, business answers, evidence, format and effort."""

import csv
import re

from nontainer.commons import Commons

from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round31 import CALLS
from .round34_audit import normalize
from .round34_review import extract
from .round35 import design, label_for
from .round35_world import EXAMPLE, RULE, memory, world


def score(base, group, ledger):
    study, block, model, task, arm = group
    files, cases = world(study, block)
    case = cases[task]
    label = label_for(group)
    folder = base / label
    result = load(folder / "result.json")
    trace = load(folder / "trace.json")
    system = load(folder / "input.json")["system"]
    parts = [p for m in trace["messages"] for p in m["parts"]]
    user = "\n".join(
        p["text"]
        for m in trace["messages"]
        if m["role"] == "user"
        for p in m["parts"]
        if p["kind"] == "text"
    )
    if (
        memory(study, block, arm).strip() not in user
        or "[truncated" in user
        or case.prompt not in user
        or user.count(RULE) != int(arm == "reminder")
        or RULE in system
        or system.count(EXAMPLE) != int(arm == "example")
        or system.count(Commons.skill_hint) != int(study == "B")
        or "stock-check" in system + user
    ):
        raise ValueError(f"Unexpected context in {label}")
    tools = [p for p in parts if p["kind"] == "tool_result"]
    commands = [
        str(p["args"].get("command", "")) for p in parts if p["kind"] == "tool_call"
    ]
    output = normalize(" ".join(str(p["content"]) for p in tools))
    answer, wrapped = extract(result["answer"])
    refs = answer.get("sources")
    cited = isinstance(refs, list) and all(ref in refs for ref in case.refs)
    evidence = all(normalize(files[ref]) in output for ref in case.refs)
    skill = "Reconstruct physical stock at opening" in output
    correction = "I confirmed the feed convention with both vendors" in output
    rule_seen = RULE in user or RULE in output
    if skill and arm != "skill":
        raise ValueError("Leaked procedure")
    complete = result["status"] == "completed"
    values = {
        k: type(answer.get(k)) is type(v) and answer[k] == v
        for k, v in case.expected.items()
    }
    correct = complete and all(values.values())
    explained = isinstance(answer.get("math"), str) and bool(answer["math"].strip())
    costs = [r for r in ledger if r["label"] == label]
    if len(costs) > CALLS or abs(sum(r["usd"] for r in costs) - result["usd"]) > 1e-8:
        raise ValueError(f"Unexpected costs for {label}")
    return {
        "study": study,
        "block": block,
        "model": model,
        "task": task,
        "arm": arm,
        "label": label,
        "completed": complete,
        "correct": correct,
        "decision": values.get("accept", values.get("covered")),
        "physical": values.get("physical"),
        "promiseable": values.get("promiseable"),
        "strict": correct and not wrapped and cited and explained and evidence,
        "supported": correct and evidence and (study == "A" or rule_seen),
        "cited": cited,
        "evidence": evidence,
        "wrapped": wrapped,
        "explained": explained,
        "skill": skill,
        "correction": correction,
        "rule_seen": rule_seen,
        "trace": any(".trace" in c for c in commands),
        "listed": any(re.search(r"ws-git\s+(?:ls|ls-tree)\b", c) for c in commands),
        "recursive": any(
            re.search(r"ws-git\s+(?:ls|ls-tree)\b[^;&|]*?-(?:\w*r|-\brecursive\b)", c)
            for c in commands
        ),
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
        raise ValueError("Unsettled or over-budget calls")
    groups = list(map(tuple, manifest["order"]))
    if groups != design():
        raise ValueError("Unmatched design")
    rows = [score(base, g, ledger) for g in sorted(groups)]
    if (
        sum(r["calls"] for r in rows) != len(ledger)
        or manifest["live"]
        and not all(r["calls"] for r in rows)
    ):
        raise ValueError("Unassigned calls")
    freeze(base / "grade.json", rows)
    with (base / "baseline.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows
