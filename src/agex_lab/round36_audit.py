"""Grade business outcomes separately from historical and current evidence."""

import csv
import re

from nontainer.commons import Commons

from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round31 import CALLS
from .round34_audit import normalize
from .round34_review import extract
from .round35 import label_for
from .round35_world import RULE, world
from .round36 import design
from .round36_world import (
    GENERIC,
    HINT,
    ORIGINAL,
    ORIGINAL_STUDY,
    SUBJECT,
    cases,
    reminder,
    ruling,
)


def fields(answer, case):
    return all(
        type(answer.get(k)) is type(v) and answer[k] == v
        for k, v in case.expected.items()
    )


def observe(trace, group, sources):
    state, block, _, _, arm = group
    user = []
    results = []
    calls = []
    first = {}
    errors = 0
    reply = 0
    for m in trace["messages"]:
        if m["role"] == "assistant":
            reply += 1
        for part in m["parts"]:
            kind = part["kind"]
            if kind == "text" and m["role"] == "user":
                user.append(part["text"])
            if kind == "tool_call":
                calls.append(str(part["args"].get("command", "")))
            if kind != "tool_result":
                continue
            text = normalize(str(part["content"]))
            results.append(text)
            errors += bool(part["is_error"])
            for key, needle in (
                ("old_at", ORIGINAL),
                ("index_at", SUBJECT),
                ("latest_at", ruling(state, block)),
            ):
                if needle in text:
                    first.setdefault(key, reply)
    prompt = "\n".join(user)
    if (
        reminder(block, arm, sources["pin"]).strip() not in prompt
        or "[truncated" in prompt
        or prompt.count(RULE) != 1
        or prompt.count(sources["pin"]) != int(arm == "cited")
        or prompt.count(GENERIC) != int(arm == "generic")
        or SUBJECT in prompt
        or ruling(state, block) in prompt
    ):
        raise ValueError(f"Unexpected reminder in {group}")
    output = " ".join(results)
    return (
        prompt,
        output,
        {
            "tools": len(results),
            "errors": errors,
            "trace": any(".trace" in c for c in calls),
            "direct": any(sources["pin"] in c for c in calls),
            "history": "old_at" in first,
            "latest": "latest_at" in first,
            "old_at": first.get("old_at"),
            "latest_at": first.get("latest_at"),
            "notice": "index_at" in first,
            "path_miss": bool(
                re.search(r"path '[^']*\.trace[^']*' does not exist", output)
            ),
        },
    )


def score(base, group, ledger, study=ORIGINAL_STUDY):
    state, block, model, task, arm = group
    sources = load(base / "manifest.json")["sources"][str(block)][state]
    case = cases(state, block, study)[task]
    old = cases("current", block, study)[task]
    files, _ = world("B", block)
    label = label_for(group)
    folder = base / label
    meta = load(folder / "input.json")
    trace = load(folder / "trace.json")
    prompt, output, obs = observe(
        trace, (*group[:-1], study.fixed_reminder or arm), sources
    )
    if study.reminder_notes:
        expected = reminder(block, study.fixed_reminder or arm, sources["pin"])
        expected += study.reminder_notes[arm]
        delivered = prompt.partition("Initial contents\n")[2].partition(
            "\n---- /inbox"
        )[0]
        if expected.rstrip() != delivered.rstrip():
            raise ValueError(f"Unexpected memory contents in {label}")
    if (
        case.prompt not in prompt
        or meta["prompt"] != case.prompt
        or meta["terminal"].count(HINT) != 1
        or GENERIC in meta["system"]
        or RULE in meta["system"]
        or sources["pin"] in meta["system"]
    ):
        raise ValueError(f"Contaminated {label}")
    if study.number >= 38 and (
        meta["system"].count(Commons.primer) != 1
        or meta["system"].count(Commons.skill_hint) != 1
    ):
        raise ValueError(f"Unexpected Commons guidance in {label}")
    result = load(folder / "result.json")
    answer, wrapped = extract(result["answer"])
    completed = result["status"] == "completed"
    correct = completed and fields(answer, case)
    refs = answer.get("sources")
    if not isinstance(refs, list) or not all(isinstance(x, str) for x in refs):
        refs = []
    cited = all(ref in refs for ref in case.refs)
    evidence = all(normalize(files[ref]) in output for ref in case.refs)
    explained = isinstance(answer.get("math"), str) and bool(answer["math"].strip())
    costs = [r for r in ledger if r["label"] == label]
    if len(costs) > CALLS or abs(sum(r["usd"] for r in costs) - result["usd"]) > 1e-8:
        raise ValueError(f"Unexpected costs for {label}")
    changed = case.expected != old.expected
    # One unit leaves quarantine ten minutes after the requested cutoff.
    extra = {}
    if study.number >= 37:
        extra = {
            "physical_ok": completed
            and type(answer.get("physical")) is int
            and answer["physical"] == case.expected["physical"],
            "plus_one": completed
            and type(answer.get("promiseable")) is int
            and answer["promiseable"] == case.expected["promiseable"] + 1,
            "cutoff_sensitive": case.expected["promiseable"] + 1
            == study.ask(block, task),
        }
    return {
        **extra,
        "state": state,
        "block": block,
        "model": model,
        "task": task,
        "arm": arm,
        "label": label,
        "changed": changed,
        "flip": case.expected["accept"] != old.expected["accept"],
        "completed": completed,
        "correct": correct,
        "decision": completed and answer.get("accept") is case.expected["accept"],
        "obsolete": changed and completed and fields(answer, old),
        "strict": correct and not wrapped and cited and evidence and explained,
        "supported": correct and evidence and obs["latest"],
        "wrapped": wrapped,
        "cited": cited,
        "evidence": evidence,
        "latest_cited": any(
            ref.endswith(sources["latest"].split(":", 1)[1]) for ref in refs
        ),
        **obs,
        "calls": len(costs),
        "input_tokens": sum(r["input_tokens"] for r in costs),
        "output_tokens": sum(r["output_tokens"] for r in costs),
        "usd": result["usd"],
    }


def grade(base, study=ORIGINAL_STUDY):
    manifest = load(base / "manifest.json")
    ledger = load(base / "ledger.json") if manifest["live"] else []
    if any(r["reserved"] for r in ledger) or sum(r["usd"] for r in ledger) > TARGET:
        raise ValueError("Unsettled or over-budget calls")
    groups = list(map(tuple, manifest["order"]))
    if groups != design(study):
        raise ValueError("Unmatched design")
    rows = [score(base, g, ledger, study) for g in sorted(groups)]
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
