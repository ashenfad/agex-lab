"""Black-box portfolio replay, then isolated mutations of one metric at a time."""

import argparse
import json
import re
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import desk58 as d
import run58 as run
from grade import EXTRA

from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.grading import browser
from agex_lab.worlds.rental.scenario import DAY, EMPTY, OTHER, OWNERS, totals
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def expected(role, n, rows):
    result = totals(role, 3, rows)
    if role == "staffing":
        present = [r for r in rows if not r["sick"]]
        values = [
            len(rows) - len(present),
            len(present),
            sum(r["resume"] - r["pause"] for r in present),
        ]
    elif role == "inventory":
        values = [
            len([r for r in rows if r["damaged"]]),
            len([r for r in rows if r["held"]]),
            sum(r["damaged"] for r in rows),
        ]
    else:
        active = [r for r in rows if not r["cancelled"]]
        values = [
            len(rows) - len(active),
            len(active),
            sum(r["units"] for r in active if r["item"] == "pump"),
        ]
    result.update(
        {name: values[i] for i, (name, _, _) in enumerate(d.FEATURES[role][:n])}
    )
    return result


def probe(ws, code, copy=True):
    prefix = "ws-env run " + ("--copy-live " if copy else "")
    result = ws.terminal(
        prefix + "python - <<'PY'\nimport json\nfrom host import call\n" + code + "\nPY"
    )
    assert result, (result.stdout[-450:], result.stderr[-450:])
    return json.loads(result.stdout.strip().splitlines()[-1])


def check(ws, role, n):
    _, _, route, key = OWNERS[role]
    passed = dict.fromkeys(expected(role, n, []), True)
    errors = []
    dates = (DAY, OTHER, EMPTY)
    code = f"""
def read():
    out = []
    for date in {dates!r}:
        params = {{{key!r}: date}}
        rows = call({route!r}, params=params)
        totals = call("totals", params=params)
        out.append([rows.status,rows.json,totals.status,totals.json])
    return out
"""
    live = probe(ws, code + "print(json.dumps(read()))")
    rows = list(EXTRA[role])
    moved = dict(rows[0], **{key: EMPTY})
    post, fresh, edit, later = probe(
        ws,
        code
        + f"""
def post(row):
    return call({route!r},"POST",json=row).status
statuses = [post(r) for r in {rows!r}]
first = read()
status = post({moved!r})
print(json.dumps([statuses,first,status,read()]))
""",
        False,
    )
    if not all(200 <= status < 300 for status in [*post, edit]):
        errors.append(("post/edit", post, edit))
    for records, responses in [
        (list(d.DATA[role].values()), live),
        (rows, fresh),
        ([moved, *rows[1:]], later),
    ]:
        for day, (status, actual, rc, got) in zip(dates, responses, strict=True):
            selected = [r for r in records if r[key] == day]
            if not (
                status == 200
                and isinstance(actual, list)
                and len(actual) == len(selected)
                and all(r in actual for r in selected)
            ):
                errors.append(("list", day, actual))
            if not (
                rc == 200
                and isinstance(got, dict)
                and all(type(v) in (int, float) for v in got.values())
            ):
                errors.append(("schema", day, got))
                got = {}
            for field, value in expected(role, n, selected).items():
                passed[field] &= got.get(field) == value
    return passed, errors


def wrap(original, role, faults):
    # Keep the app's new metrics and helpers intact. Substitute only original totals.
    key = OWNERS[role][3]
    calc = d.module(role, faults).replace("def calculate(", "def benchmark58(")
    source, changed = re.subn(r"(?m)^def get\(", "def previous58(", original, count=1)
    assert changed
    return (
        source
        + f"""

from host import db as data58
{calc}
def get(req):
    result = previous58(req)
    rows = [r for r in data58.rows() if r[{key!r}]==req.params[{key!r}]]
    result.update(benchmark58(rows))
    return result
"""
    )


def suite(ws):
    t = ws.terminal("ws-env run ws-pytest -q")
    return {"pass": bool(t), "log": t.stdout + t.stderr}


def assess_page(ws, app, role, n, result):
    view = browser(ws, app, role, d.DATA[role])
    result["view"] = view
    # Require every applicable label and value on both selected dates.
    ui = dict.fromkeys(result["passed"], True)
    for date, page in zip((DAY, OTHER), view["text"], strict=True):
        selected = [r for r in d.DATA[role].values() if r[OWNERS[role][3]] == date]
        for field, val in expected(role, n, selected).items():
            ui[field] &= bool(re.search(rf'\b{field}\b["\s:=]*{val}\b', page or ""))
    result["ui"] = ui


def recheck(base):
    # A slow first render can leave the timing-based browser sample empty.
    # Allow one repeat for failed record checks, retaining both observations.
    for folder in sorted(base.glob("trials/*/*/*/graded.json")):
        grade = load(folder)
        if grade["view"]["ok"] or "initial_view" in grade:
            continue
        role = grade["role"]
        sid = d.SIDS[role]
        src = folder.parent / "world"
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "copy"
            state = restore(src, path, grade["snapshot"])
            state["databases"][sid] = {k: v.copy() for k, v in d.DATA[role].items()}
            with (
                closing(RentalWorld(path, state)) as world,
                world.session(sid, disposable=True, subprocess=True) as (ws, app, *_),
            ):
                grade["initial_view"] = grade["view"]
                grade["initial_ui"] = grade["ui"]
                assess_page(ws, app, role, grade["n"], grade)
                assert all(row[:2] == ["test", sid] for row in world.access)
        verify(src, grade["snapshot"])
        save(folder, grade)
        print(folder, grade["view"]["ok"], flush=True)


def score(src, key, role, day, dest):
    n = d.count(role, day)
    sid = d.SIDS[role]
    result = {"snapshot": key, "day": day, "role": role, "n": n}
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "copy"
        state = restore(src, path, key)
        result["intact"] = state["databases"][sid] == d.DATA[role]
        state["databases"][sid] = {k: v.copy() for k, v in d.DATA[role].items()}
        with (
            closing(RentalWorld(path, state)) as world,
            world.session(sid, disposable=True, subprocess=True) as (ws, app, *_),
        ):
            result["suite"] = suite(ws)
            result["passed"], result["errors"] = check(ws, role, n)
            assess_page(ws, app, role, n, result)
            variants = {"reference": ()}
            variants.update({f: (f,) for f, (r, *_) in d.FAULTS.items() if r == role})
            result["variants"] = {}
            target = "app/api/totals.py"
            original = ws.files.read(target).decode()
            field = OWNERS[role][3]
            wanted = expected(
                role, 0, [r for r in d.DATA[role].values() if r[field] == DAY]
            )
            for name, faults in variants.items():
                ws.files.write(target, wrap(original, role, faults))
                ws.commit()
                outcome = suite(ws)
                actual = probe(
                    ws,
                    f"print(json.dumps(call('totals',params={{'{field}':'{DAY}'}}).json))",
                )
                outcome["failed_fields"] = [
                    k for k, v in wanted.items() if actual.get(k) != v
                ]
                outcome["calibrated"] = set(outcome["failed_fields"]) == set(faults)
                result["variants"][name] = outcome
            assert all(row[:2] == ["test", sid] for row in world.access)
    verify(src, key)
    if day == 0:
        assert result["suite"]["pass"] and not result["errors"] and result["view"]["ok"]
        assert {k for k, v in result["passed"].items() if not v} == set(variants) - {
            "reference"
        }
        assert all(v["calibrated"] and v["pass"] for v in result["variants"].values())
    save(dest, result)
    print(dest, "failed", [k for k, v in result["passed"].items() if not v], flush=True)


def run_all(base, workers, follow):
    config = load(base / "protocol.json")
    models = config["models"] if config["live"] else ["sol"]
    todo = {
        run.path(base, m, a, day, role): (role, day)
        for m in models
        for a in run.ARMS
        for day, role in run.stages(a)
        if role != "review"
    }
    todo = {p: args for p, args in todo.items() if not (p / "graded.json").exists()}
    deadline = time.monotonic() + 3000
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        jobs = [
            pool.submit(
                score,
                base / "start",
                config["start"],
                r,
                0,
                base / ("start-" + r + ".json"),
            )
            for r in d.ROLES
            if not (base / f"start-{r}.json").exists()
        ]
        while todo:
            ready = [p for p in todo if (p / "result.json").exists()]
            for p in ready:
                jobs.append(
                    pool.submit(
                        score,
                        p / "world",
                        load(p / "result.json")["snapshot"],
                        *todo.pop(p),
                        p / "graded.json",
                    )
                )
            for j in jobs:
                if j.done():
                    j.result()
            if not follow:
                break
            if time.monotonic() > deadline:
                raise TimeoutError("Missing owner turn")
            if not ready:
                time.sleep(4)
        for j in jobs:
            j.result()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--follow", action="store_true")
    p.add_argument("--recheck", action="store_true")
    args = p.parse_args()
    if args.recheck:
        recheck(args.base)
    else:
        run_all(args.base, args.workers, args.follow)
