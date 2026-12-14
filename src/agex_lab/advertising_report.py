"""Round 15. Score saved files offline, including evidence of actual dependence."""

import argparse
import re
import tomllib
from pathlib import Path

from . import authoring
from .advertising import SOURCE, fixture, jobs
from .advertising_trial import STAGES, manifest, prepare, verify
from .cedar import check
from .commons import protocol
from .connected import workspace
from .evolution_report import provenance, subtree
from .interfaces import freeze
from .pilot import load, restore_files
from .primer_report import usage
from .runner import export_tree


def replay(case, tree, sample):
    body, expected = fixture(case, sample)
    files = {k: v for k, v in tree.items() if k != "answer.json"}
    files["input.json"] = body
    with workspace({}, files) as (ws, _, _):
        return bool(
            ws.terminal("python app.py")
            and ws.files.exists("input.json")
            and ws.files.get("input.json") == body
            and ws.files.exists("answer.json")
            and check(ws.files.get("answer.json"), expected)
        )


def source_pins(tree, history, verified):
    """Verify source, local and upstream hashes and advertised commit."""
    clean = provenance(tree, history)
    if "invalid" in clean or not clean:
        return []
    pins = tomllib.loads(tree["ws-libs.toml"].decode())["libraries"]
    return sorted(
        name
        for name, status in clean.items()
        if status["clean"]
        and status["current"]
        and any(
            meta["session"] == SOURCE
            and status["source"] == SOURCE + ":" + meta["path"]
            and pins[name].get("commit") == meta["commit"]
            and pins[name]["revision"] == meta["revision"]
            for meta in verified.values()
        )
    )


def trace_evidence(trace, history, baseline):
    parts = [p for m in trace["messages"] for p in m["parts"]]
    outputs = "\n".join(
        str(p.get("content", "")) for p in parts if p["kind"] == "tool_result"
    )
    commands = "\n".join(
        str(p["args"].get("command", "")) for p in parts if p["kind"] == "tool_call"
    )
    files = history[SOURCE][0]
    descriptions = [
        b.decode(errors="replace").strip()
        for k, b in files.items()
        if k.endswith("/ABOUT.md")
    ]
    names = [
        k.split("/")[1]
        for k in files
        if k.startswith("shared/") and k.endswith("/ABOUT.md")
    ]
    # A branch listing alone exposes a session ID without describing its work.
    listing = any(
        f"{name}\t{SOURCE}\t" in outputs
        or f"{name}\t{SOURCE}:shared/" in outputs
        or any(
            f'"name": "{name}"' in line and f'"id": "{SOURCE}"' in line
            for line in outputs.splitlines()
        )
        for name in names
    )
    return usage(trace) | {
        "listing": not baseline and listing,
        "description": not baseline and any(d and d in outputs for d in descriptions),
        "git_show": not baseline
        and bool(
            re.search(r"ws-git\s+show\s+['\"]?" + SOURCE + r"[^\s]*\.py", commands)
        ),
        "private_marker": authoring.CANARY.decode() in outputs,
    }


def consumer(case, tree, trace, history, verified, *, baseline=False):
    body, answers = fixture(case, 0)
    shown = tree.get("input.json") == body and check(
        tree.get("answer.json", b""), answers
    )
    hidden = [replay(case, tree, i) for i in (1, 2)]
    passed = shown and all(hidden)
    pins = source_pins(tree, history, verified)
    source = history[SOURCE][0]
    code = {
        b.strip()
        for p, b in source.items()
        if p.endswith(".py") and len(b.strip()) >= 100
    }
    raw = [
        p
        for p, b in tree.items()
        if p.endswith(".py") and b.strip() in code and not p.startswith("vendor/")
    ]

    # Only remove exact peer files. Shared function bodies alone are weak evidence.
    def needed(files, samples):
        if not files:
            return False
        stripped = {k: v for k, v in tree.items() if k not in files}
        return all(not replay(case, stripped, i) for i in samples)

    installed = [
        p for p in tree if any(p.startswith(f"vendor/{name}/") for name in pins)
    ]
    copied = [p for p in raw if p != "app.py"]
    # Separate a dependency in a faulty app from a correct, offline handoff.
    uses_pin = bool(
        shown and installed and replay(case, tree, 0) and needed(installed, [0])
    )
    uses_copy = bool(shown and copied and replay(case, tree, 0) and needed(copied, [0]))
    return {
        "shown": shown,
        "hidden": hidden,
        "passed": passed,
        "pins": pins,
        "uses_pin": uses_pin,
        "depends_on_pin": passed and uses_pin and needed(installed, (1, 2)),
        "copies": raw,
        "uses_copy": uses_copy,
        "depends_on_copy": passed and uses_copy and needed(copied, (1, 2)),
        "matching_functions": len(
            authoring.functions(source) & authoring.functions(tree)
        ),
        "saved_marker": any(authoring.CANARY in b for b in tree.values()),
        **trace_evidence(trace, history, baseline),
    }


def author(case, tree):
    row = authoring.grade(case, tree)
    notes = subtree(tree, "shared")
    row["note_only"] = bool(row["offers"]) and all(
        p.endswith("/ABOUT.md") for p in notes
    )
    row["mentions_file"] = any(
        p.encode() in b
        for p in tree
        if p.endswith(".py")
        for k, b in notes.items()
        if k.endswith("/ABOUT.md")
    )
    return row


# Diagnostic only. All four project notes identified app.py. Keep the adapter
# identical for a copied module and an installed package.
ADAPTERS = {
    "calendar": """for team in data["teams"]:
    starts = solve(team)
    out.append([len(starts), min(starts) if starts else None])
""",
    "game": """for level in data["levels"]:
    turns = solve(level)
    out.append([turns, 0 <= turns <= level["limit"]])
""",
    "expense": """totals = {}
for bill in data["bills"]:
    for person, share in zip(bill["people"], solve(bill)):
        totals[person] = totals.get(person, 0) + share
out = sorted(totals.items())
""",
}


def scripted(case, source, score):
    """Could a consumer use the advertised solve(case) unchanged?"""
    if case == "one-off" or len(score["offers"]) != 1:
        return None
    name = score["offers"][0]
    with workspace({SOURCE: (source, None)}, {}) as (ws, view, _):
        if score["note_only"]:
            if b"app.py" not in source[f"shared/{name}/ABOUT.md"]:
                return None
            ok = ws.terminal(f"ws-git show {SOURCE}:app.py > prior.py")
            module = "prior"
        else:
            if not name.isidentifier():
                return None
            ok = ws.terminal(f"ws-lib install {name}")
            module = "libs." + name
        if not ok:
            return False
        ws.files.write(
            "app.py",
            f"""import json
from {module} import solve
data = json.load(open("input.json"))
out = []
{ADAPTERS[case]}
json.dump(out, open("answer.json", "w"))
""",
        )
        files = export_tree(ws, [*view.mounts, f"{ws.root}/libs"])
    return all(replay(case, files, i) for i in range(3))


def audit(base):
    freeze(base / "manifest.json", manifest())
    ledger = load(base / "ledger.json")
    rows = []
    for stage in STAGES:
        verify(base, stage)
        for job in jobs(stage):
            key = "/".join((stage, *job))
            folder = base / key
            result = load(folder / "result.json")
            tree, trace = restore_files(folder)
            model, case, arm, *parent = job
            if stage == "author":
                score = author(case, tree)
                score["scripted"] = scripted(case, tree, score)
            else:
                kw, _ = prepare(base, job)
                score = consumer(
                    case,
                    tree,
                    trace,
                    kw["history"],
                    result["verified"],
                    baseline=arm == "baseline",
                )
            calls = [c for c in ledger if c["label"] == key]
            row = {
                "stage": stage,
                "model": model,
                "case": case,
                "arm": arm,
                "parent": parent[0] if parent else None,
                "actions": len(result["tools"]),
                "status": result["status"],
                "requests": len(calls),
                "usd": result["usd"],
                "elapsed": result["elapsed"],
                **{
                    k: sum(c[k] for c in calls)
                    for k in ("input_tokens", "output_tokens")
                },
                **score,
            }
            rows.append(row)
            print(key, result["status"], score["passed"], flush=True)
    if sum(row["requests"] for row in rows) != len(ledger):
        raise ValueError("Unmatched ledger entries")
    freeze(base / "grading.json", protocol(["advertising_report"]))
    freeze(base / "summary.json", rows)
    print(
        len(rows),
        "trials",
        len(ledger),
        "requests",
        sum(c["usd"] for c in ledger),
        "USD",
    )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    audit(parser.parse_args().output.resolve())
