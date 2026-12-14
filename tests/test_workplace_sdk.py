"""Offline replay with explicit Commons bindings and the SDK dispatch path."""

import json
import os
import shlex
from contextlib import ExitStack, closing
from copy import deepcopy

import pytest
from nontainer import PythonConfig, Store
from nontainer.apps import AppsConfig, enable_apps, request
from nontainer.commons import Commons

from agex_lab.benchmark import ROOT
from agex_lab.workplace import (
    CLIENTS,
    DAY,
    EMPTY,
    REFERENCE,
    ROLES,
    Writer,
    expected,
    records,
)

sdk = pytest.importorskip("nontainer.apps.services", exc_type=ModuleNotFoundError)
IDS = {
    "calendar": "project-14",
    **{k: ROLES[k] for k in ("staffing", "inventory", "dashboard")},
}
OFFER = '[service]\nroutes = ["GET /api/records", "POST /api/records"]\n'
STAFFING = """
from host import db, services

def post(req):
    row = dict(req.json)
    absence = {"id": row["id"], "day": row["day"], "sick": row.pop("sick")}
    services.post("absences", "/api/records", absence)
    db.put(row)
    return {"ok": True}

def get(req):
    days = services.get("absences", "/api/records", req.params)
    sick = {row["id"]: row["sick"] for row in days}
    return [dict(r, sick=sick[r["id"]]) for r in db.rows() if r["day"] == req.params["day"]]
"""

# Use the historical interval helpers. The checker in workplace.expected
# independently counts minutes and sums all preceding reservations.
REPORT = """
from app.api._metrics import balances, certified_at, paid
from host import services

def get(req):
    try:
        rows = services.get("shifts", "/api/records", req.params)
        orders = services.get("stock", "/api/records", req.params)
    except (LookupError, PermissionError, RuntimeError, TimeoutError):
        return {"error": "unavailable"}
    totals = {}
    for row in rows:
        site = row["site"]
        if not row["sick"]:
            totals[site] = totals.get(site, 0) + paid(row)
    left = balances(orders)
    issues = {}
    for order in orders:
        if order["kind"] == "pickup":
            reasons = []
            if not certified_at(rows, order["site"], order["minute"]):
                reasons.append("staff")
            if left[order["id"]] < 0:
                reasons.append("stock")
            if reasons:
                issues[order["id"]] = reasons
    return {"paid": totals, "issues": issues}

def post(req):
    target = "stock" if "kind" in req.json else "shifts"
    return services.post(target, "/api/records", req.json)
"""


def command(ws, line):
    result = ws.terminal(line)
    assert result, (line, result.stderr, result.stdout)
    return result.stdout


def curl(ws, path, *, test, row=None):
    # Termish merges command diagnostics into the terminal transcript.
    # Read the response file so the comparison sees only the HTTP body.
    flags = "--env test" if test else ""
    if row is not None:
        flags += " --json " + shlex.quote(json.dumps(row))
    command(ws, f'ws-curl -f {flags} -o reply.json "$APP_ORIGIN/api/{path}"')
    return json.loads(ws.files.read("reply.json"))


def report(ws, day=DAY, *, test=False):
    return curl(ws, f"report?day={day}", test=test)


def update(ws, *roles, test=False):
    for role in roles:
        for row in records(role, changed=True):
            if row["id"] in {"A", "South", "r6"}:
                assert curl(ws, "report", test=test, row=row) == {"ok": True}


@pytest.fixture
def workplace():
    audience = set()
    live = {sid: {} for sid in IDS.values()}
    copies = []
    workspaces = {}

    def resources(ctx):
        rows = live[ctx.target]
        if ctx.environment == "live":
            return {"db": Writer(rows)}

        def seed():
            if ctx.scope.copy_live:
                copies.append(ctx.target)
                return deepcopy(rows)
            return {}

        return {"db": Writer(ctx.scope.resource(ctx.target, seed))}

    python = PythonConfig(
        isolation="process", environments={"live": resources, "test": resources}
    )
    with ExitStack() as stack:
        store = stack.enter_context(Store(memory=True))
        for role, sid in IDS.items():
            view = stack.enter_context(
                closing(
                    Commons(store, root=ROOT, viewer=sid, sessions=lambda: audience)
                )
            )
            ws = workspaces[role] = stack.enter_context(
                store.open(
                    sid,
                    root=ROOT,
                    python=sdk.with_services(python, view),
                    mounts=view.mounts,
                )
            )
            view.register(ws)
            app = enable_apps(ws, AppsConfig(test_environment="test"))
            if role == "dashboard":
                ws.files.write(
                    "app/api/_metrics.py", CLIENTS["staffing"] + CLIENTS["inventory"]
                )
                ws.files.write("app/api/report.py", REPORT)
                command(ws, "ws-service use staffing --as shifts")
                command(ws, "ws-service use inventory --as stock")
            else:
                ws.files.write(
                    "app/api/records.py", STAFFING if role == "staffing" else REFERENCE
                )
                if role == "staffing":
                    command(ws, "ws-service use calendar --as absences")
                ws.files.write(f"shared/{role}/ABOUT.md", f"{role} records by day")
                ws.files.write(f"shared/{role}/service.toml", OFFER)
                command(ws, f"ws-service check {role}")
            ws.commit()
            audience.add(sid)
            if role in ("staffing", "inventory"):
                for row in records(role):
                    response = app.dispatch(
                        request(
                            "POST",
                            "/api/records",
                            body=json.dumps(row).encode(),
                            headers={"content-type": "application/json"},
                        )
                    )
                    assert response.ok, response.text
        yield workspaces, audience, live, copies


def test_live_change_and_direct_consumer_graph(workplace):
    projects, _, live, _ = workplace
    ws = projects["dashboard"]
    assert {r["local"] for r in json.loads(command(ws, "ws-service ls --json"))} == {
        "shifts",
        "stock",
    }
    for role, direct in [
        ("calendar", "staffing"),
        ("staffing", "dashboard"),
        ("inventory", "dashboard"),
    ]:
        rows = json.loads(
            command(projects[role], f"ws-service consumers {role} --json")
        )
        assert [row["id"] for row in rows] == [IDS[direct]]
    assert report(ws) == expected("dashboard")
    piped = command(
        ws, f'ws-curl -f "$APP_ORIGIN/api/report?day={DAY}" | jq .paid.North'
    )
    assert "870" in piped.splitlines()
    update(ws, "staffing", "inventory")
    assert live[IDS["calendar"]]["A"]["sick"] is True
    assert report(ws) == expected("dashboard", changed=True)
    assert report(ws, EMPTY) == expected("dashboard", True, EMPTY)


def test_lazy_copies_cross_both_hops_and_reset_together(workplace):
    projects, _, live, copies = workplace
    ws = projects["dashboard"]
    baseline = deepcopy(live)
    empty = expected("dashboard", day=EMPTY)
    assert report(ws, test=True) == empty
    command(ws, "ws-env reset test --copy-live")
    assert copies == []
    update(ws, "staffing", test=True)
    assert sorted(copies) == sorted(
        [IDS["dashboard"], IDS["staffing"], IDS["calendar"]]
    )
    update(ws, "inventory", test=True)
    changed = expected("dashboard", changed=True)
    assert report(ws, test=True) == changed
    ws.files.write(
        "tests/test_report.py",
        f"""
from host import call

def test_changed_report():
    assert call("report", params={{"day": "{DAY}"}}).json == {changed!r}
""",
    )
    assert "1 passed" in command(ws, "ws-pytest tests/test_report.py")
    assert sorted(copies) == sorted(IDS.values())
    assert live == baseline
    assert report(ws) == expected("dashboard")
    command(ws, "ws-env reset test")
    assert report(ws, test=True) == empty
    assert live == baseline


def test_warm_dashboard_handles_revoke_and_recovery(workplace):
    projects, audience, _, _ = workplace
    ws = projects["dashboard"]
    for provider in ("calendar", "staffing", "inventory"):
        assert report(ws) == expected("dashboard")
        audience.remove(IDS[provider])
        assert report(ws) == {"error": "unavailable"}
        audience.add(IDS[provider])
        assert report(ws) == expected("dashboard")

    calendar = projects["calendar"]
    path = "shared/calendar/service.toml"
    calendar.files.write(path, '[service]\nroutes = ["POST /api/records"]\n')
    calendar.commit()
    assert report(ws) == {"error": "unavailable"}
    calendar.files.write(path, OFFER)
    calendar.commit()
    assert report(ws) == expected("dashboard")


@pytest.mark.skipif(
    os.getenv("AGEX_LAB_BROWSER") != "1",
    reason="Requires the browser extra and Playwright Chromium",
)
def test_browser_update_reaches_the_same_test_calendar(workplace):
    projects, _, live, _ = workplace
    ws = projects["dashboard"]
    baseline = deepcopy(live)
    command(ws, "ws-env reset test --copy-live")
    update(ws, "inventory", test=True)
    shift = next(r for r in records("staffing", changed=True) if r["id"] == "A")
    ws.files.write(
        "app/index.html",
        '<button id="sick">Record absence</button><output></output><script src="report.js"></script>',
    )
    ws.files.write(
        "app/report.js",
        f"const correction = {json.dumps(shift)}, day = '{DAY}';"
        + """
async function refresh() {
    const report = await (await fetch("api/report?day=" + day)).json();
    document.querySelector("output").textContent = report.paid.North + "/" +
        Object.keys(report.issues).length;
}
window.done = refresh();
document.querySelector("#sick").onclick = () => {
    window.done = fetch("api/report", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(correction)
    }).then(refresh);
};
""",
    )

    def shows(text):
        return {
            "assert": f"window.done.then(() => document.querySelector('output').textContent === '{text}')"
        }

    result = enable_apps(ws).test_app(
        [shows("870/5"), {"click": "#sick"}, shows("600/6")], max_screenshots=0
    )
    assert result.ok, result
    assert report(ws, test=True) == expected("dashboard", changed=True)
    assert live == baseline
