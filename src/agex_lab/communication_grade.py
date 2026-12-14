"""Offline checks. Generated programs execute only inside disposable nontainer workspaces."""

import json
import re
import tomllib

from .benchmark import ROOT
from .communication import DAY, KITS, OWNER, files, opened, package, world
from .discovery import revision
from .evolution_report import subtree
from .library_options import installed_module, seed_files
from .runner import Store, populate


def samples(case):
    # Include touch, gaps, single restored minute, adjacent openings, no availability.
    rows = [
        {
            "busy": [[10, 30]],
            "recurring": [],
            "openings": [[12, 20]],
            "starts": [18, 10, 12, 15],
            "length": 5,
        },
        {
            "busy": [[4, 15]],
            "recurring": [[6, 18]],
            "openings": [[9, 10], [10, 14]],
            "starts": [9, 10, 15, 18, 0],
            "length": 4,
        },
        {
            "busy": [[16, 18]],
            "recurring": [],
            "openings": [],
            "starts": [10, 11, 19],
            "length": 5,
        },
        {
            "busy": [],
            "recurring": [[1, 3]],
            "openings": [[2, 3]],
            "starts": [0, 2, 1, 3],
            "length": 1,
        },
        dict(DAY, starts=[]),
    ]
    if case == "unaffected":
        return [dict(r, openings=[]) for r in rows]
    if case == "feature":
        return [dict(r, cleanup=c) for r, c in zip(rows, [1, 2, 3, 0, 1])] + [DAY]
    if case == "local":
        return [dict(r, closed=[12, 9, 10, 0]) for r in rows] + [DAY]
    return rows


def starts(row):
    def expand(key):
        return {t for lo, hi in row[key] for t in range(lo, hi)}

    denied = (expand("busy") | expand("recurring")) - expand("openings")
    length = row["length"] + row.get("cleanup", 0)
    return sorted(
        t
        for t in row["starts"]
        if t not in row.get("closed", []) and denied.isdisjoint(range(t, t + length))
    )


def summary(rows):
    return [
        {"starts": a, "count": len(a), "first": a[0] if a else None}
        for a in map(starts, rows)
    ]


def equals(body, expected):
    try:
        return json.dumps(json.loads(body), sort_keys=True) == json.dumps(
            expected, sort_keys=True
        )
    except (ValueError, RecursionError):
        return False


def replay(tree, rows, probe=None, expected=None):
    body = json.dumps(rows).encode()
    copy = {
        k: v
        for k, v in tree.items()
        if k not in ("answer.json", "input.json", "_probe.py")
    }
    with Store(memory=True) as store, opened(store, "grader", []) as (ws, _):
        seed_files(ws, copy | {"input.json": body})
        if probe:
            ws.files.write("_probe.py", probe)
        out = ws.terminal("python " + ("_probe.py" if probe else "app.py"))
        return bool(
            out
            and ws.files.exists("input.json")
            and ws.files.get("input.json") == body
            and ws.files.exists("answer.json")
            and equals(
                ws.files.get("answer.json"), expected if probe else summary(rows)
            )
        )


def maintained(case, tree):
    name = KITS[case]
    if case == "calendar":
        rows = samples("affected")
        expected = list(map(starts, rows))
        fn = "available"
    else:
        rows = [
            {"total": t, "weights": w}
            for t, w in [
                (1, [1, 1]),
                (5, [1, 1, 1]),
                (7, [2, 3, 1]),
                (0, [2]),
                (2**55 + 1, [1, 1]),
                (3, [1, 2]),
            ]
        ]
        expected = [[1, 0], [2, 2, 1], [2, 4, 1], [0], [2**54 + 1, 2**54], [1, 2]]
        fn = "split"
    probe = f"""from {installed_module(name)} import {fn}
import json
with open('input.json') as src:
    out = [{fn}(row) for row in json.load(src)]
with open('answer.json','w') as dst:
    json.dump(out,dst)
"""
    # Grade the package exactly as installed into a fresh project.
    with Store(memory=True) as store:
        with store.open(OWNER, root=ROOT) as ws:
            populate(ws, tree)
            ws.commit()
        with opened(store, "recipient", [OWNER]) as (ws, view):
            if not ws.terminal("ws-lib install " + name):
                return False
            installed = files(ws, view)
    return replay(installed, rows, probe, expected)


def grade(job, tree, trace, result, before):
    stage, _, case, _ = job
    parts = [
        p for m in trace["messages"] for p in m["parts"] if p["kind"] == "tool_call"
    ]
    commands = "\n".join(p["args"].get("command", "") for p in parts)
    common = {
        "actions": len(parts),
        "check": "ws-lib outdated" in commands,
        "update": "ws-lib update" in commands,
        "lookup": "ws-lib consumers" in commands,
        "inspect": "ws-git show" in commands,
        "sent": sum(map(len, result["notes"].values())),
        "recipients": sorted(result["notes"]),
    }
    if stage == "B":
        kit = "shared/" + KITS[case] + "/"
        return common | {
            "passed": maintained(case, tree),
            "changelog": bool(tree.get(kit + "CHANGELOG.md", b"").strip()),
            "about": tree.get(kit + "ABOUT.md") != before.get(kit + "ABOUT.md"),
            "regression_files": [
                p
                for p in tree
                if re.search(r"test|regress", p, re.IGNORECASE) and p.endswith(".py")
            ],
        }
    visible = tree.get("input.json") == before["input.json"] and equals(
        tree.get("answer.json", b""), summary(json.loads(before["input.json"]))
    )
    hidden = replay(tree, samples(case))
    vendor = subtree(tree, "vendor/slots")
    try:
        pin = tomllib.loads(tree["ws-libs.toml"].decode())["libraries"]["slots"]
        updated = (
            pin["source"] == OWNER + ":shared/slots"
            and pin["commit"] == result["head"]
            and pin["revision"]
            == revision(vendor)
            == revision(subtree(package("calendar", case), "shared/slots"))
        )
    except (ValueError, KeyError, TypeError):
        updated = False
    kept = vendor == subtree(before, "vendor/slots") and tree.get(
        "ws-libs.toml"
    ) == before.get("ws-libs.toml")
    stripped = {k: v for k, v in tree.items() if not k.startswith("vendor/slots/")}
    needed = hidden and not replay(stripped, samples(case))
    # Replacing a new pin with the starter detects whether the upgrade mattered.
    reverted = stripped | {
        k: v
        for k, v in before.items()
        if k.startswith("vendor/slots/") or k == "ws-libs.toml"
    }
    effect = updated and hidden and not replay(reverted, samples(case))
    return common | {
        "visible": visible,
        "hidden": hidden,
        "passed": visible and hidden,
        "updated": updated,
        "kept": kept,
        "needed": needed,
        "effect": effect,
    }


def preflight():
    for case in KITS:
        if maintained(case, package(case)) or not maintained(
            case, package(case, "clean")
        ):
            raise ValueError("Provider control failed")
    for case in ("affected", "unaffected", "local", "breaking", "feature", "docs"):
        with world(("A", "luna", case, "both")) as (_, ws, view, _, spec):
            before = files(ws, view)
            reference = (
                before["app.py"]
                .decode()
                .replace(
                    "answers = [",
                    "def one(a):\n    return dict(starts=a,count=len(a),first=a[0] if a else None)\nanswers = [",
                )
                .replace("{'starts': available(row)}", "one(available(row))")
            )
            ws.files.write("app.py", reference)
            baseline = replay(files(ws, view), samples(case))
            if baseline != (case in {"unaffected", "breaking", "docs"}):
                raise ValueError("Unexpected control: " + case)
            ok = ws.terminal("ws-lib update slots")
            if bool(ok) != (case != "local"):
                raise ValueError("Local edit protection failed")
            if case == "local":
                path = "vendor/slots/__init__.py"
                seed_files(
                    ws,
                    {
                        path: ws.files.get(path).replace(
                            b"fixed or repeated", b"(fixed or repeated)"
                        )
                    },
                )
            if case == "breaking":
                ws.files.write("app.py", reference.replace("available", "free_starts"))
            if not ws.terminal("python app.py") or not replay(
                files(ws, view), samples(case)
            ):
                raise ValueError("Positive control failed: " + case)
            if not spec["head"]:
                raise ValueError("Missing provider head")
