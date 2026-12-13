"""Regrade all saved trials and compare only complete sets of discovery cases."""

import json
from collections import Counter
from contextlib import closing
from pathlib import Path

from nontainer import Store

from .benchmark import ROOT
from .commons import protocol
from .discovery import EXTRA, baseline, matched, request, revision, trials, validate
from .interfaces import digest
from .pilot import load, restore_files
from .report import selection_matches, terminal_signals
from .runner import populate
from .scenarios import CASES, catalog, grade_native
from .vendor_trial import (
    ARMS,
    HIDDEN,
    LOCK,
    Vendor,
    answer,
    grade,
    matches,
    pins,
    setup,
)


def diagnose(tree, case, stage):
    """Replay an offline failure twice in disposable workspaces, keeping the original grade."""
    if "solve.py" not in tree:
        return {"error": "missing script"}
    outcomes = {}
    for inject in (False, True):
        with closing(Store(memory=True)) as store, store.open("probe", root=ROOT) as ws:
            data = {
                k: v for k, v in tree.items() if k not in ("answer.json", "input.json")
            }
            if inject:
                data["solve.py"] = (
                    f'__file__ = "{ROOT}/solve.py"\n'.encode() + data["solve.py"]
                )
            populate(ws, data)
            ws.files.write("input.json", json.dumps(HIDDEN))
            result = ws.terminal("python solve.py")
            passed = (
                result.exit_code == 0
                and ws.files.exists("answer.json")
                and matches(ws.files.get("answer.json"), answer(case, stage, HIDDEN))
            )
            if not inject:
                if passed:
                    raise ValueError("Offline failure did not reproduce")
                outcomes["error"] = (
                    result.stderr.strip().splitlines() or ["wrong output"]
                )[-1]
            else:
                outcomes["file_probe"] = passed
    return outcomes


def integrity(tree, name, stage):
    prefix = f"vendor/{name}/"
    files = {k.removeprefix(prefix): v for k, v in tree.items() if k.startswith(prefix)}
    try:
        pin = pins(tree.get(LOCK, b"")).get(name, {})
    except ValueError:
        pin = {}
    v = Vendor(stage, "managed")
    with (
        closing(Store(memory=True)) as store,
        store.open("verify", root=ROOT, mounts=v.mounts) as ws,
    ):
        populate(ws, tree)
        v.register(ws)
        result = ws.terminal("ws-lib update " + name)
        return {
            "tree_matches_pin": revision(files) == pin.get("revision"),
            "refresh_ok": result.exit_code == 0,
        }


def audit(folder, stage, job, base=None):
    model, case, *_, arm = job
    tree, trace = restore_files(folder)
    saved = load(folder / "request.json")
    result = load(folder / "result.json")
    events = load(folder / "events.json")
    score = load(folder / "grade.json")
    if stage == "find":
        _, expected = catalog(case, int(job[2]))
        checked = grade_native(CASES[case], expected, True, trace, tree)
        if saved["expected"] != expected:
            raise ValueError(f"Changed IDs at {folder}")
    else:
        kwargs, expected = setup(base, stage, job)
        if request(kwargs, expected) != saved:
            raise ValueError(f"Changed handoff at {folder}")
        checked = grade(stage, job, tree)
    if score != checked:
        raise ValueError(f"Cannot reproduce {folder}")
    parts = [p for m in trace["messages"] for p in m["parts"]]
    refusals = sum(
        "control flow is not supported" in p["content"]
        for p in parts
        if p["kind"] == "tool_result"
    )
    paths = {e["args"][0] for e in events if e["command"] == "read"}
    lookups = [
        e["args"][0] for e in events if e["command"] == "ws-commons" and e["args"]
    ]
    return {
        "stage": stage,
        "model": model,
        "case": case,
        "arm": arm,
        "size": int(job[2]) if stage == "find" else None,
        **score,
        **(integrity(tree, case, stage) if arm == "managed" else {}),
        **(diagnose(tree, case, stage) if score.get("offline") is False else {}),
        "status": result["status"],
        "actions": len(result["tools"]),
        "requests": result["requests"],
        "usd": result["usd"],
        **result["usage"],
        **terminal_signals(trace),
        "loops": refusals,
        "leading": selection_matches(trace, expected) if stage == "find" else None,
        "index": "/INDEX.tsv" in paths,
        "lookups": lookups,
        "search": "search" in lookups,
        "about": sum(p.endswith("/ABOUT.md") for p in paths),
        "provenance": sum(p.endswith("/.source.json") for p in paths),
        "ws_lib": [
            e["args"] for e in events if e["command"] == "ws-lib" and not e.get("error")
        ],
        "library_errors": sum(
            e["command"] == "ws-lib" and "error" in e for e in events
        ),
    }


def records(source, base):
    pins = load(base / "manifest.json")
    if pins["baseline"] != validate(source) or protocol(pins["code"]) != pins["code"]:
        raise ValueError("Round 4 baseline or study changed")
    if (base / "vendor.json").exists() and load(base / "vendor.json") != protocol(
        ["vendor_trial"]
    ):
        raise ValueError("Vendor code changed")
    seen = set()
    for job in trials():
        prefix = job[:-1]
        if prefix in seen:
            continue
        seen.add(prefix)
        folders = [base / "find" / Path(*prefix) / arm for arm in EXTRA]
        if not all((p / "grade.json").exists() for p in folders):
            continue
        yield audit(baseline(source, job), "find", (*prefix, "commons"))
        for arm, folder in zip(EXTRA, folders, strict=True):
            if load(folder / "request.json") != matched(source, (*prefix, arm)):
                raise ValueError(f"Unmatched {folder}")
            yield audit(folder, "find", (*prefix, arm))
    for stage in ("install", "update"):
        for path in sorted((base / stage).glob("*/*/*/grade.json")):
            job = path.parent.relative_to(base / stage).parts
            if stage == "update":
                key = "/".join(job)
                parent = base / "install" / key
                if load(base / "parents.json")[key] != [
                    digest((parent / f).read_bytes())
                    for f in ("trace.json", "tree.tar")
                ]:
                    raise ValueError(f"Changed install artifacts for {key}")
            yield audit(path.parent, stage, job, base)


def fraction(rows, k):
    return f"{sum(bool(r[k]) for r in rows)}/{len(rows)}"


def report(source, base):
    rows = list(records(source, base))
    ledger = load(base / "ledger.json")
    counts = Counter(c["label"] for c in ledger if not c["reserved"])
    current = [r for r in rows if r["arm"] != "commons"]
    for r in current:
        pieces = [r["stage"], r["model"], r["case"]]
        if r["size"]:
            pieces.append(str(r["size"]))
        if counts["/".join([*pieces, r["arm"]])] != r["requests"]:
            raise ValueError("Request count differs")
    settled = sum(c["usd"] for c in ledger if not c["reserved"])
    if (
        sum(counts.values()) == sum(r["requests"] for r in current)
        and abs(settled - sum(r["usd"] for r in current)) > 1e-8
    ):
        raise ValueError("Ledger mismatch")
    (base / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(
        "Discovery       8    40   200  total   loops    ids   cut  actions   inputs   USD"
    )
    for arm in ("commons", *EXTRA):
        g = [r for r in rows if r["arm"] == arm]
        cells = " ".join(
            f"{fraction([r for r in g if r['size'] == s], 'passed'):>5}"
            for s in (8, 40, 200)
        )
        print(
            f"{arm:<12}{cells} {fraction(g, 'passed'):>6} {fraction(g, 'loops'):>7} "
            f"{fraction(g, 'provenance'):>6} {fraction(g, 'truncated'):>5} {sum(r['actions'] for r in g):>7} "
            f"{sum(r['input_tokens'] for r in g):>8} {sum(r['usd'] for r in g):.5f}"
        )
    print("Packages             pass   held out   source   pins   actions   USD")
    for stage in ("install", "update"):
        for arm in ARMS:
            g = [r for r in rows if r["stage"] == stage and r["arm"] == arm]
            if g:
                print(
                    f"{stage + ' ' + arm:<19} {fraction(g, 'passed'):>5} {fraction(g, 'offline'):>9} "
                    f"{fraction(g, 'exact_code'):>8} {fraction(g, 'pinned'):>6} "
                    f"{sum(r['actions'] for r in g):>8} {sum(r['usd'] for r in g):.5f}"
                )
    failed = [r for r in current if r.get("offline") is False]
    managed = [r for r in rows if r["arm"] == "managed"]
    if managed:
        print(
            "Clean managed trees:",
            fraction(managed, "tree_matches_pin"),
            "repeat refresh:",
            fraction(managed, "refresh_ok"),
        )
    if failed:
        print(
            "Offline failures passing after supplying __file__:",
            fraction(failed, "file_probe")
            if all("file_probe" in r for r in failed)
            else "some scripts missing",
        )
    print(
        f"{len(current)} new grades. {len(ledger)} calls. USD {settled:.5f} settled. "
        f"{sum(c['reserved'] for c in ledger)} outstanding holds."
    )
