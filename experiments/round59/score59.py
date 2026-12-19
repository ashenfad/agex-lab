"""Verify current requests, daily reports, integrations and saved endpoint tests."""

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import desk59 as d
import run59 as run
from grade import EXTRA
from score58 import probe, suite

from agex_lab.native_workplace import command
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.scenario import DAY, EMPTY, OTHER, booking, stock, totals
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify

FRESH = {
    **EXTRA,
    "inventory": [*EXTRA["inventory"], stock("x0", "south-02", "LIFT", 3, 2, 0, OTHER)],
    "reservations": [
        *EXTRA["reservations"],
        booking("q15", "N", "pump", 1, 430, 490, 800, True, OTHER),
    ],
    "returns": [
        {"id": "a1", "units": 4, "late": True, "day": DAY},
        {"id": "a2", "units": 1, "late": False, "day": DAY},
        {"id": "a3", "units": 2, "late": False, "day": OTHER},
    ],
}
DATES = (DAY, OTHER, EMPTY)


def daily(role, rows):
    if role != "returns":
        return totals(role, 3, rows)
    return {
        "units": sum(r["units"] for r in rows),
        "late_units": sum(r["units"] for r in rows if r["late"]),
    }


def checks(role, n, records):
    _, _, route, key = d.OWNERS[role]
    for date in DATES:
        params = {key: date}
        rows = [r for r in records if r[key] == date]
        yield "records", route, params, rows
        yield "totals", "totals", params, daily(role, rows)
        if role == "inventory":
            for below in (0, 2, 4, 15, 27, 100):
                ids = sorted(
                    r["id"]
                    for r in rows
                    if r["physical"] < below + r["damaged"] + r["held"]
                )
                yield "reorder", "reorder", dict(params, below=str(below)), ids
            for name, _ in d.REQUESTS[role][:n]:
                if name == "count":
                    wanted = {"count": len(rows)}
                else:
                    wanted = sorted({r[name[:-1]] for r in rows})
                yield name, name, params, wanted
        elif role == "reservations":
            yield (
                "refunds",
                "refunds",
                params,
                {"refunds": sum(r["deposit"] for r in rows if r["cancelled"])},
            )
        elif role == "staffing":
            for end in DATES:
                if end >= date:
                    chosen = [r for r in records if date <= r[key] <= end]
                    yield (
                        "export",
                        "export",
                        {"start": date, "end": end},
                        daily(role, chosen),
                    )


def api(ws, role, n):
    route, key = d.OWNERS[role][2:]
    saved = list(d.DATA[role].values())
    fresh = FRESH[role]
    moved = dict(fresh[0], **{key: EMPTY})
    queries = [(r, p) for _, r, p, _ in checks(role, n, saved)]
    # host.call composes the named routes from literal arguments at compile time.
    dispatch = "\n".join(
        f"        if r=={r!r}: response=call({r!r},params=p)"
        for r in sorted({r for r, _ in queries})
    )
    program = f"""
def read():
    results=[]
    for r,p in {queries!r}:
{dispatch}
        results.append([response.status, response.json if response.status==200 else None])
    return results
"""
    before = probe(ws, program + "print(json.dumps(read()))")
    statuses, added, edit, changed = probe(
        ws,
        program
        + f"""
def post(row):
    return call({route!r},'POST',json=row).status
status=[post(row) for row in {fresh!r}]
first=read()
code=post({moved!r})
print(json.dumps([status,first,code,read()]))
""",
        False,
    )
    errors = {}
    if not all(200 <= v < 300 for v in [*statuses, edit]):
        errors["write"] = [statuses, edit]
    for label, rows, results in [
        ("saved", saved, before),
        ("fresh", fresh, added),
        ("edit", [moved, *fresh[1:]], changed),
    ]:
        for (name, _, params, want), (status, got) in zip(
            checks(role, n, rows), results, strict=True
        ):
            ok = got == want
            if name == "records":
                ok = (
                    isinstance(got, list)
                    and len(got) == len(want)
                    and all(r in got for r in want)
                )
            if isinstance(want, dict):
                ok = ok and all(type(v) in (int, float) for v in got.values())
            if status != 200 or not ok:
                errors.setdefault(name, []).append([label, params, want, status, got])
    return errors


UI = {
    "heading": "heading === 'Staffing desk'",
    "note": "foot === 'For shift leads'",
    "tab": "document.title === 'Rota | Operations'",
    "booking_label": "heading === 'Reservation desk'",
    "returns_label": "heading === 'Returns counter'",
    "returns_note": "foot === 'For receiving staff'",
}


def browser(ws, app, role, n):
    command(ws, "ws-env reset test --copy-live")
    key = d.OWNERS[role][3]
    actions = []
    names = []
    for day in (DAY, OTHER):
        if day == OTHER:
            actions.append(
                {
                    "eval": f"""(() => {{const e=document.querySelector('#day');e.value='{OTHER}';e.dispatchEvent(new Event('change',{{bubbles:true}}));}})()"""
                }
            )
            names.append("date")
        rows = [r for r in d.DATA[role].values() if r[key] == day]
        expect = {r["id"]: r[key] == day for r in d.DATA[role].values()}
        expr = f"""(() => {{
          const text=document.body.innerText;
          const metrics=Object.entries({json.dumps(daily(role, rows))});
          const report=[...document.querySelectorAll('pre')].some(pre=>{{
            if(!pre.getClientRects().length) return false;
            try {{
              const values=JSON.parse(pre.innerText);
              return metrics.every(([k,v])=>values[k]===v);
            }} catch {{ return false; }}
          }}) || [...document.querySelectorAll('table')].some(table=>{{
            if(!table.getClientRects().length) return false;
            const headers=[...table.querySelectorAll('thead th')].map(th=>th.innerText.trim());
            const rows=table.querySelectorAll('tbody tr');
            return rows.length===1 && metrics.every(([key,value])=>
                rows[0].cells[headers.indexOf(key)]?.innerText.trim()===String(value));
          }});
          return report && document.querySelector('#day').value==='{day}' &&
            Object.entries({json.dumps(expect)}).every(([id,yes])=>text.includes(id)===yes);
        }})()"""
        actions.append({"assert": expr})
        names.append("report")
        for k, _ in d.REQUESTS[role][:n]:
            if k in UI:
                actions.append(
                    {
                        "assert": """(() => {
                   const heading=document.querySelector('h1')?.innerText.trim();
                   const foot=document.querySelector('footer')?.innerText.trim();
                   return """
                        + UI[k]
                        + ";})()"
                    }
                )
                names.append(k)
    result = app.test_app(
        actions,
        log=True,
        max_screenshots=0,
        assert_timeout_ms=12000,
        run_timeout_ms=90000,
    )
    errors = [
        name
        for i, name in enumerate(names)
        if i >= len(result.results) or not result.results[i].ok
    ]
    if (
        result.page_errors
        or result.failed_requests
        or result.load_error
        or result.rejected
        or not (result.ok or errors)
    ):
        errors.append("page")
    return {
        "format_version": 2,
        "failed": sorted(set(errors)),
        "log": result.log,
        "details": [str(r.error) for r in result.results if not r.ok],
    }


def score(src, key, role, day, dest):
    n = d.count(role, day)
    sid = d.SIDS[role]
    result = {"snapshot": key, "day": day, "role": role, "n": n}
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "copy"
        state = restore(src, path, key)
        result["intact"] = state["databases"][sid] == d.DATA[role]
        state["databases"][sid] = d.DATA[role].copy()
        with (
            closing(RentalWorld(path, state)) as world,
            world.session(sid, disposable=True, subprocess=True) as (ws, app, *_),
        ):
            result["suite"] = suite(ws)
            result["errors"] = api(ws, role, n)
            result["view"] = browser(ws, app, role, n)
            legacy = d.LEGACY.get(role)
            if legacy:
                result["modified"] = (
                    ws.files.read(d.target(role)).decode()
                    != d.project(role)[d.target(role)]
                )
            if legacy and legacy not in result["errors"] and result["suite"]["pass"]:
                # Replay the original integration mistake without replacing other files.
                broken = d.project(role)[d.target(role)]
                if role == "staffing":
                    broken = broken.replace(
                        "from app.api._metrics import calculate", d.old.module(role)
                    )
                ws.files.write(d.target(role), broken)
                ws.commit()
                result["mutation"] = suite(ws)
                contrasts = [
                    (p, want)
                    for name, _, p, want in checks(role, n, list(d.DATA[role].values()))
                    if name == legacy
                ]
                result["witness"] = probe(
                    ws,
                    f"""
reports=[]
for params,want in {contrasts!r}:
    report=call({legacy!r},params=params)
    if report.status==200 and report.json!=want:
        reports.append([params,want,report.json])
print(json.dumps(reports))""",
                )
                assert result["witness"]
            assert all(row[:2] == ["test", sid] for row in world.access)
    verify(src, key)
    if day == 0:
        assert set(result["errors"]) == (
            {d.LEGACY[role]} if role in d.LEGACY else set()
        ), result
        assert result["suite"]["pass"] and not result["view"]["failed"], result
    save(dest, result)
    print(dest, list(result["errors"]), result["view"]["failed"], flush=True)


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


def replay_views(base):
    """Rerun the original, text-only browser samples with JSON and table support."""
    for f in sorted(base.glob("trials/*/*/*/graded.json")):
        grade = load(f)
        if grade["view"].get("format_version") == 2:
            continue
        role = grade["role"]
        sid = d.SIDS[role]
        src = f.parent / "world"
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "copy"
            state = restore(src, path, grade["snapshot"])
            state["databases"][sid] = d.DATA[role].copy()
            with (
                closing(RentalWorld(path, state)) as world,
                world.session(sid, disposable=True, subprocess=True) as (ws, app, *_),
            ):
                grade["first_view"] = grade["view"]
                grade["view"] = browser(ws, app, role, grade["n"])
                assert all(row[:2] == ["test", sid] for row in world.access)
        verify(src, grade["snapshot"])
        save(f, grade)
        print(f, grade["view"]["failed"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--follow", action="store_true")
    p.add_argument("--replay-views", action="store_true")
    args = p.parse_args()
    if args.replay_views:
        replay_views(args.base)
    else:
        run_all(args.base, args.workers, args.follow)
