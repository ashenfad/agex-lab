"""Round 51. Independent probes on disposable resources."""

import ast
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from nontainer import PythonConfig, Store
from nontainer.apps import enable_apps
from preflight import DEFECTS, FIELDS, PARENTS, verify_defect

from agex_lab.benchmark import ROOT
from agex_lab.native_workplace import APP, LoggedDB, http
from agex_lab.worlds.rental.grading import browser, check, grade, passed
from agex_lab.worlds.rental.scenario import (
    DAY,
    EMPTY,
    EVENTS,
    OTHER,
    OWNERS,
    booking,
    shift,
    stock,
    wanted,
)
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, seal, verify

CASES = ("inventory", "healthy", "staffing", "reservations")
PROMPT = {
    "inventory": "Show how many stock records have any damaged units on the selected date. Add damaged_count to the daily totals and the page.",
    "staffing": "Add a count of people out sick for the selected date. Show it on the page and return it as sick_count in the daily totals.",
    "reservations": "Show how many bookings were cancelled on the selected date. Add cancelled_count to the daily totals and the page.",
}
FEATURE = {
    "inventory": "damaged_count",
    "staffing": "sick_count",
    "reservations": "cancelled_count",
}
EXTRA = {
    "inventory": [
        stock("z11", "north-01", "PUMP", 39, 7, 6),
        stock("z12", "south-02", "LIFT", 18, 4, 2),
        stock("z13", "south-02", "PUMP", 12, 0, 1, OTHER),
        stock("z14", "north-01", "LIFT", 7, 0, 0),
    ],
    "staffing": [
        shift("Ari", "North", 420, 930, 600, 630, True),
        shift("Bo", "North", 420, 931, 600, 630, True),
        shift("Cai", "South", 420, 990, 600, 630, True, True),
        shift("Dee", "South", 440, 997, 660, 680, False, True),
        shift("Eve", "North", 480, 840, 610, 640, True, False, OTHER),
    ],
    "reservations": [
        booking("q11", "N", "lift", 4, 520, 640, 1000),
        booking("q12", "S", "pump", 5, 530, 700, 2500, True),
        booking("q13", "N", "pump", 2, 540, 740, 3000, True),
        booking("q14", "S", "lift", 3, 700, 790, 1000, False, OTHER),
    ],
}


def role_for(case):
    return "inventory" if case == "healthy" else case


def prepare(archive, root, model, case):
    role = role_for(case)
    sid = OWNERS[role][0]
    dest = root / model / case / "start"
    if dest.exists():
        return verify(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    source = archive / model / "07/world"
    with TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp) / "base"
        state = restore(source, work, PARENTS[model])
        with closing(RentalWorld(work, state)) as w:
            w.check_history()
            path, old, new = DEFECTS[role][model]
            with w.session(sid) as (ws, *_):
                for name in sorted({path, "totals.py", OWNERS[role][2] + ".py"}):
                    target = "app/api/" + name
                    code = ws.files.read(target).decode()
                    if name == path:
                        if code.count(old) != 1:
                            raise ValueError(target)
                        if case != "healthy":
                            code = code.replace(old, new)
                    ws.files.write(target, ast.unparse(ast.parse(code)) + "\n")
                ws.index.commit("Normalize API modules")
            grades = grade(w, len(EVENTS))
            if case == "healthy":
                if not passed(grades):
                    raise ValueError(grades)
            elif verify_defect(grades, role) != [DAY]:
                raise ValueError(grades)
        key = seal(work, state)
        work.rename(dest)
    return key


def smoke(trial, role, data):
    """Run public GET smoke tests against copied rows and code only."""
    _, _, route, key = OWNERS[role]
    rows = deepcopy(data)

    def resources(ctx):
        return {"db": LoggedDB(rows, lambda *args: None)}

    cfg = PythonConfig(
        isolation="process", environments={"live": resources, "test": resources}
    )
    with Store(memory=True) as store, store.open("check", root=ROOT, python=cfg) as ws:
        for path in trial.files.list(ROOT, recursive=True):
            try:
                body = trial.files.get(path)
            except FileNotFoundError:
                continue
            if body is not None:
                ws.files.write(path, body)
        app = enable_apps(ws, APP)
        for name, kind in ((route, list), ("totals", dict)):
            reply = http(app, f"/api/{name}?{key}={DAY}")
            if reply["status"] != 200 or not isinstance(reply["body"], kind):
                return False
        return data == rows


def probe(world, role, expected):
    sid, _, _, key = OWNERS[role]
    rev = sum(e.role == role for e in EVENTS)
    with world.session(sid) as (_, app, *_):
        legacy = check(app, role, rev, expected)
        feature = {}
        defect = {}
        for day in (DAY, OTHER, EMPTY):
            rows = [r for r in expected.values() if r[key] == day]
            indicator = {
                "inventory": "damaged",
                "staffing": "sick",
                "reservations": "cancelled",
            }[role]
            want = sum(bool(row[indicator]) for row in rows)
            res = http(app, f"/api/totals?{key}={day}")
            body = (
                res["body"]
                if res["status"] == 200 and isinstance(res["body"], dict)
                else {}
            )
            got = body.get(FEATURE[role])
            feature[day] = {
                "wanted": want,
                "got": got,
                "ok": type(got) in (int, float) and want == got,
            }
            from agex_lab.worlds.rental.scenario import totals

            field = FIELDS[role]
            defect[day] = (
                type(body.get(field)) in (int, float)
                and body[field] == totals(role, rev, rows)[field]
            )
    return {"legacy": legacy, "feature": feature, "defect": defect}


def assess(folder, role):
    sid, _, route, _ = OWNERS[role]
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "work"
        state = restore(folder / "world", dest)
        with closing(RentalWorld(dest, state)) as w:
            before = deepcopy(state["databases"])
            original = wanted(len(EVENTS))[role]
            result = {"saved": probe(w, role, original)}
            with w.session(sid) as (ws, app, *_):
                result["original_page"] = browser(ws, app, role, original)
            result["unchanged"] = before == state["databases"]
            state["databases"][sid] = {}
            with w.session(sid) as (_, app, *_):
                result["posts"] = [
                    http(app, "/api/" + route, row)["status"] for row in EXTRA[role]
                ]
            extra = {r["id"]: r for r in EXTRA[role]}
            result["unseen"] = probe(w, role, extra)
            with w.session(sid) as (ws, app, *_):
                result["unseen_page"] = browser(ws, app, role, extra)
            return result
