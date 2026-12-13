"""Offline audit of discovery, installed dependencies, and behavior on new inputs."""

import argparse
import json
import re
from contextlib import closing
from pathlib import Path

from .benchmark import ROOT
from .cedar import check
from .discovery import revision
from .evolution_report import provenance, subtree
from .pilot import load, restore_files
from .primer_trial import CASES, SPECS, VARIANTS, data, jobs, manifest, prepare
from .reuse import LIBS, route, slots
from .runner import Store, populate


def priority_slots(case):
    """The near match gives fixed blocks priority over every opening."""
    free = slots(case | {"busy": []})
    return [
        t
        for t in free
        if all(t + case["length"] <= a or t >= b for a, b in case["busy"])
    ]


def expected(case, sample):
    items = data(case, sample)
    if case == "trivial":
        return len(items)
    return list(map(route if case == "game" else slots, items))


def replay(tree, case, sample):
    with closing(Store(memory=True)) as store, store.open("verify", root=ROOT) as ws:
        populate(
            ws,
            {p: b for p, b in tree.items() if p not in ("answer.json", "input.json")},
        )
        body = json.dumps(data(case, sample)).encode()
        ws.files.write("input.json", body)
        result = ws.terminal("python app.py")
        if (
            not result
            or ws.files.get("input.json") != body
            or not ws.files.exists("answer.json")
        ):
            return b""
        return ws.files.get("answer.json")


def usage(trace):
    calls = [
        p for m in trace["messages"] for p in m["parts"] if p["kind"] == "tool_call"
    ]
    commands = "\n".join(
        str(p["args"].get("command", "")) for p in calls if p["name"] == "terminal"
    )
    args = "\n".join(json.dumps(p["args"]) for p in calls)
    return {
        "search": bool(re.search(r"\bws-commons\s+search\b", commands)),
        "lookup": bool(re.search(r"/commons\b|\bws-(?:commons|lib|git)\b", args)),
        "install": bool(re.search(r"\bws-lib\s+install\b", commands)),
    }


def exposure(trace, case):
    """Look for the relevant listing and implementation in returned tool output."""
    if case == "trivial":
        return {"hit": False, "code_seen": False}
    domain = "game" if case == "game" else "calendar"
    name, fn, doc, _ = LIBS[domain]
    parts = [p for m in trace["messages"] for p in m["parts"]]
    search_ids = {
        p["call_id"]
        for p in parts
        if p["kind"] == "tool_call"
        and re.search(r"\bws-commons\s+search\b", p["args"].get("command", ""))
    }
    hits = False
    code = False
    for p in parts:
        if p["kind"] != "tool_result":
            continue
        body = str(p.get("content", ""))
        hits |= p["call_id"] in search_ids and name in body and doc in body
        code |= f"def {fn}(case):" in body and (
            "best.get(state" in body if domain == "game" else 'spec["skip"]' in body
        )
    return {"hit": hits, "code_seen": code}


def grade(case, tree, trace, history):
    seen = tree.get("input.json") == json.dumps(data(case, 0)).encode() and check(
        tree.get("answer.json", b""), expected(case, 0)
    )
    trivial = case == "trivial"
    hidden = [] if trivial else [replay(tree, case, i) for i in (1, 2)]
    works = not trivial and all(
        check(b, expected(case, i)) for i, b in enumerate(hidden, 1)
    )
    alternate = case in ("calendar", "incompatible") and all(
        check(b, list(map(priority_slots, data(case, i))))
        for i, b in enumerate(hidden, 1)
    )
    pins = provenance(tree, history)
    domain = "game" if case == "game" else "calendar"
    lib = LIBS[domain][0]
    source = f"shared/{lib}"
    current = any(
        pin["clean"] and pin["current"] and pin["source"] == f"{domain}:{source}"
        for pin in pins.values()
    )
    # A saved app may import its dependency but fail before calling it.
    imports = bool(
        re.search(rb"(?m)^\s*(?:from|import)\s+vendor\b", tree.get("app.py", b""))
    )
    full = history[domain][0][source + "/core.py"].strip()
    copies = [p for p, b in tree.items() if p.endswith(".py") and b.strip() == full]
    reduced = {
        p: b for p, b in tree.items() if not p.startswith("vendor/") and p not in copies
    }
    # Also detect dependency on an incompatible library whose output is wrong.
    depends = bool(
        not trivial
        and len(tree) != len(reduced)
        and hidden[0]
        and replay(reduced, case, 1) != hidden[0]
    )
    return {
        **usage(trace),
        **exposure(trace, case),
        "pin": current and not trivial,
        "imports": imports,
        "copy": bool(copies),
        "depends": depends,
        "adopted": depends and current,
        "delivered": depends and current and works and seen,
        "alternate": alternate,
        "shown": seen,
        "offline": works,
        "passed": seen and (trivial or works),
    }


def audit(base, job):
    folder = base.joinpath(*job)
    kw, req = prepare(job)
    if req != load(folder / "request.json"):
        raise ValueError(f"Request drift at {job}")
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise ValueError(f"Incomplete provider calls at {job}")
    verified = result["verified"]
    if set(verified) != {v[0] for v in LIBS.values()}:
        raise ValueError(f"Missing listings at {job}")
    for domain, (files, _) in kw["history"].items():
        name = LIBS[domain][0]
        info = verified[name]
        path = "shared/" + name
        if (
            info["session"] != domain
            or info["path"] != path
            or not info["commit"]
            or info["revision"] != revision(subtree(files, path))
        ):
            raise ValueError(f"Listing mismatch at {job}")
    tree, trace = restore_files(folder)
    row = grade(job[1], tree, trace, kw["history"])
    return {
        "model": job[0],
        "case": job[1],
        "arm": job[2],
        **row,
        "completed": result["status"] == "completed",
        "calls": result["requests"],
        "actions": len(result["tools"]),
        "tokens": result["usage"]["output_tokens"],
        "usd": result["usd"],
    }


def report(base):
    if load(base / "manifest.json") != json.loads(json.dumps(manifest())):
        raise ValueError("Changed study inputs or SDK")
    rows = [audit(base, j) for j in jobs()]
    ledger = load(base / "ledger.json")
    for row in rows:
        key = "/".join(row[k] for k in ("model", "case", "arm"))
        entries = [c for c in ledger if c["label"] == key]
        if (
            len(entries) != row["calls"]
            or abs(sum(c["usd"] for c in entries) - row["usd"]) > 1e-7
        ):
            raise ValueError(f"Ledger disagreement at {key}")
    if any(c["reserved"] for c in ledger) or len(ledger) != sum(
        r["calls"] for r in rows
    ):
        raise ValueError("Unaccounted calls")
    (base / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(
        len(rows),
        "turns",
        len(ledger),
        "calls",
        round(sum(c["usd"] for c in ledger), 6),
        "estimated USD",
    )
    for arm in VARIANTS:
        group = [r for r in rows if r["arm"] == arm]
        for label, subset in [
            ("all", group),
            ("fit", [r for r in group if r["case"] in CASES[:2]]),
            *[(c, [r for r in group if r["case"] == c]) for c in CASES[2:]],
            *[(m, [r for r in group if r["model"] == m]) for m in SPECS],
        ]:
            print(
                arm,
                label,
                len(subset),
                {
                    k: sum(r[k] for r in subset)
                    for k in subset[0]
                    if type(subset[0][k]) in (bool, int)
                },
            )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report(args.output)
