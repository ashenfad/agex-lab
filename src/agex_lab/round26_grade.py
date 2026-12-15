"""Offline evidence for Round 26. Separate directory visibility from actual tool use."""

import argparse
import re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from .native_workplace import IDS, Lab
from .pilot import load
from .round24_grade import probe
from .round25 import reply
from .round26 import (
    ARMS,
    COMMON,
    MODELS24,
    OTHERS,
    TASKS,
    order,
    owner,
    profile,
    workspace,
)
from .round26_owners import GUIDE
from .runner import save
from .sharing import CONTROLS
from .workplace import DAY, OWNERS
from .workplace_trial import tree_at

REAL = {IDS[name] for name in OWNERS}


def analyze(folder):
    request = load(folder / "request.json")
    result = load(folder / "result.json")
    trace = load(folder / "trace.json")
    aliases = {r["name"]: r["id"] for r in request["listings"]}
    finals = reply(folder) if result["status"] == "completed" else ""
    calls = []
    ids = set()
    failures = []
    invalid = []
    turn = 0
    for m in trace["messages"]:
        if m["role"] == "assistant":
            turn += 1
        for part in m["parts"]:
            if m["role"] == "assistant" and "INVALID_JSON" in part.get("args", {}):
                invalid.append(turn)
            tool = part.get("name")
            if m["role"] == "assistant" and tool in ("terminal", "run_python"):
                args = part["args"]
                code = args.get("command", args.get("code", ""))
                if any(
                    term in code
                    for term in ("commons", "ws-service", "ws-sessions", "ws-git")
                ):
                    calls.append(code)
            if m["role"] == "tool":
                text = part["content"]
                if tool in ("terminal", "run_python"):
                    ids.update(re.findall(r"\bproject-\d+\b", text))
                if part.get("is_error"):
                    failures.append([tool, text[-275:]])
    tree = tree_at(folder)

    def mentions(name, text):
        return bool(re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", text))

    def refs(text):
        return sorted(
            {
                v
                for k, v in aliases.items()
                if v in REAL and (mentions(v, text) or mentions(k, text))
            }
        )

    return {
        "completed": result["status"] == "completed",
        "budget": result.get("budget", False),
        "stop": result.get("message"),
        "invalid_arguments": invalid,
        "attempted_binding": any(
            re.search(r"\bws-service\s+use\s+[\w]", s) for s in calls
        ),
        "requests": result["requests"],
        "usd": result["usd"],
        "visible": sorted(set(aliases.values()) & REAL),
        "searched": any(re.search(r"\bws-commons\s+search\b", s) for s in calls),
        "inspected": any("commons" in s for s in calls),
        "returned": sorted(ids & REAL),
        "other_ids": sorted(ids - REAL),
        "owner_refs": refs(finals),
        "targeted": refs("\n".join(calls)),
        "bindings": result["bindings"],
        "writes": result["live_writes"],
        "html": "app/index.html" in tree,
        "calls": calls,
        "errors": failures,
        "final": finals,
    }


def evaluate(base):
    rows = {}
    groups = defaultdict(list)
    ledger = defaultdict(list)
    if (base / "ledger.json").exists():
        for charge in load(base / "ledger.json"):
            ledger[charge["label"]].append(charge)
    for model, arm, task in order():
        folder = base / model / f"{arm}-{task}" / "dashboard/build"
        if not (folder / "result.json").exists():
            continue
        req = load(folder / "request.json")
        policy, oriented = ARMS[arm]
        brief = base / model / "brief" / policy
        assert req["listings"] == load(brief / "directory.json")
        assert {entry["id"] for entry in req["listings"]} == REAL | OTHERS.keys()
        assert all(not entry["capabilities"] for entry in req["listings"])
        assert not req["before"] and not req["prior"]
        assert req["prompt"] == TASKS[task] + COMMON
        overview = "\nWorkspace overview\n" + load(brief / "output.json")["text"]
        system = req["system"]
        if oriented:
            assert overview in system
            system = system.replace(overview, "", 1)
        groups[model, task, policy].append((system, req["tools"]))
        row = analyze(folder)
        charges = ledger[str(folder.relative_to(base))]
        assert len(charges) == row["requests"]
        row["invalid_output_tokens"] = [
            charges[i - 1]["output_tokens"] for i in row["invalid_arguments"]
        ]
        key = f"{model}/{arm}/{task}"
        rows[key] = row
        print(
            key,
            *(int(row[k]) for k in ("completed", "searched", "inspected")),
            len(row["visible"]),
            len(row["returned"]),
            len(row["targeted"]),
            len(row["owner_refs"]),
            row["requests"],
            round(row["usd"], 3),
        )
    for group in groups.values():
        assert all(entry == group[0] for entry in group)
    save(base / "observations.json", rows)
    return rows


def check_owners(base):
    for model in MODELS24:
        for role in (*OWNERS, *CONTROLS):
            path = owner(base, model, role)
            req = load(path / "request.json")
            assert GUIDE in req["system"]
            tree = tree_at(path)
            generated = base / model / "profiles" / role
            assert load(generated / "input.json")["data"] == {
                "request": req["prompt"],
                "answer": reply(path),
            }
            synthetic = profile(load(generated / "output.json")["text"])
            initial = [n for n in tree if n.startswith("shared/")]
            follow = path.parent / "natural"
            changes = []
            if (follow / "result.json").exists():
                after = tree_at(follow)
                changes = sorted(
                    n for n in tree.keys() | after.keys() if tree.get(n) != after.get(n)
                )
            print(
                model,
                role,
                "initial",
                initial,
                "requested",
                changes,
                "host",
                list(synthetic),
                flush=True,
            )
            if role in OWNERS:
                with Lab() as lab:
                    lab.seed(role, tree)
                    lab.populate(role)
                    lab.populate(role, True)


def browser_replay(base, folder):
    model = folder.parents[2].name
    arm = folder.parents[1].name.split("-")[0]
    policy, _ = ARMS[arm]
    with workspace(base, model, policy) as lab:
        lab.seed("dashboard", tree_at(folder))
        with lab.session("dashboard") as (ws, app, *_):
            observation = probe(ws, app, DAY)
            save(folder / "browser.json", observation)
            return observation["ok"]


def replay_all(base):
    jobs = []
    for model, arm, task in order():
        folder = base / model / f"{arm}-{task}" / "dashboard/build"
        if (
            (folder / "result.json").exists()
            and not (folder / "browser.json").exists()
            and "app/index.html" in tree_at(folder)
        ):
            jobs.append(folder)
    with ProcessPoolExecutor(max_workers=2, mp_context=get_context("spawn")) as pool:
        runs = [(f, pool.submit(browser_replay, base, f)) for f in jobs]
        for path, job in runs:
            print(path, job.result(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--owners", action="store_true")
    args = parser.parse_args()
    if args.owners:
        check_owners(args.base)
    evaluate(args.base)
    if args.browser:
        replay_all(args.base)
