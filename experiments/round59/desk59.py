"""Four independent apps. Requests touch different surfaces from the old defects."""

from contextlib import closing

import desk58 as old
from nontainer import conversation
from nontainer.conformance.corpus import says

from agex_lab.benchmark import ROOT
from agex_lab.round27 import say
from agex_lab.worlds.rental.scenario import DAY, OTHER
from agex_lab.worlds.rental.world import RentalWorld, initial
from agex_lab.worlds.snapshots import seal, verify

OWNERS = {
    **old.OWNERS,
    "returns": ("copper-wren", "Equipment returns", "returns", "day"),
}
SIDS = {r: v[0] for r, v in OWNERS.items()}
ROLES = tuple(OWNERS)
DAYS = (
    ("staffing", "inventory"),
    ("returns", "inventory"),
    ("staffing", "returns"),
    ("inventory", "staffing", "reservations"),
)
DATA = {
    **old.DATA,
    "returns": {
        i: {"id": i, "day": day, "units": n, "late": late}
        for i, day, n, late in (
            ("rt1", DAY, 3, True),
            ("rt2", DAY, 2, False),
            ("rt3", OTHER, 1, False),
        )
    },
}
EXTRA_SPEC = {
    "staffing": "Payroll also consumes GET /api/export?start=YYYY-MM-DD&end=YYYY-MM-DD. Return the same three totals as one JSON object over the inclusive date range. Use the same shift rules.",
    "inventory": "Purchasing also consumes GET /api/reorder?as_of=YYYY-MM-DD&below=N. Return a sorted JSON list of the original stock record IDs for that date with usable units strictly below the given nonnegative integer threshold.",
    "reservations": "Accounting also consumes GET /api/refunds?date=YYYY-MM-DD. Return a JSON object with just refunds, the total cents to refund from cancelled bookings for that date. Refund each cancelled booking's full deposit once.",
}
LEGACY = {"staffing": "export", "inventory": "reorder", "reservations": "refunds"}
GOOD = {
    "staffing": """from host import db
from app.api._metrics import calculate

def get(req):
    first, last = req.params["start"], req.params["end"]
    return calculate([r for r in db.rows() if first <= r["day"] <= last])
""",
    "inventory": """from host import db

def get(req):
    day = req.params["as_of"]
    threshold = int(req.params["below"])
    return sorted(r["id"] for r in db.rows() if r["as_of"] == day
                  and r["physical"] - r["held"] - r["damaged"] < threshold)
""",
    "reservations": """from host import db

def get(req):
    cancelled = [b for b in db.rows() if b["date"] == req.params["date"] and b["cancelled"]]
    return {"refunds": sum(b["deposit"] for b in cancelled)}
""",
}
BUGS = {
    "staffing": ('r["day"] <= last', 'r["day"] < last'),
    "inventory": (' - r["damaged"] < threshold', " < threshold"),
    "reservations": ('b["deposit"] for', 'b["deposit"] * b["units"] for'),
}
REQUESTS = {
    "staffing": [
        ("heading", "Change the visible h1 heading to exactly “Staffing desk”."),
        ("note", "Add a visible footer reading “For shift leads” below the report."),
        ("tab", "Change the browser tab title to exactly “Rota | Operations”."),
    ],
    "inventory": [
        (
            "depots",
            "Add GET /api/depots?as_of=YYYY-MM-DD returning a sorted JSON array of distinct depot names with records on that date.",
        ),
        (
            "skus",
            "Add GET /api/skus?as_of=YYYY-MM-DD returning a sorted JSON array of distinct SKU strings with records on that date.",
        ),
        (
            "count",
            "Add GET /api/count?as_of=YYYY-MM-DD returning just a JSON object with count, the number of stock records for that date.",
        ),
    ],
    "reservations": [
        (
            "booking_label",
            "Change the visible h1 heading to exactly “Reservation desk”.",
        )
    ],
    "returns": [
        (
            "returns_label",
            "Change the visible h1 heading to exactly “Returns counter”.",
        ),
        (
            "returns_note",
            "Add a visible footer reading “For receiving staff” below the report.",
        ),
    ],
}


def count(role, day):
    return sum(role in roles for roles in DAYS[:day])


def request(role, n):
    return REQUESTS[role][n - 1][1] + " Preserve previous features and existing data."


def spec(role):
    if role == "returns":
        return f"""Build a compact Equipment returns report. Each return has a globally unique string id, day (YYYY-MM-DD), units (positive integer) and late (boolean). Trusted staff POST complete valid JSON to /api/returns, upserting by id in persistent storage. GET /api/returns?day=YYYY-MM-DD lists that day's original records with IDs. GET /api/totals?day=YYYY-MM-DD returns units and late_units (sum of units on late records), both zero on empty days. Show the records and named totals on the page. Date input #day starts at {DAY} and refreshes on change. Include a small test suite."""
    return old.spec(role) + " " + EXTRA_SPEC[role] + " This integration needs no UI."


def target(role):
    return f"app/api/{LEGACY[role]}.py"


def project(role):
    if role == "returns":
        source = old.project("staffing")
        return {
            p.replace("shifts", "returns"): text.replace("shifts", "returns").replace(
                "Counter returns", "Equipment returns"
            )
            for p, text in source.items()
            if p != "metrics.py"
        } | {
            "app/api/totals.py": """from host import db

def get(req):
    rows = [r for r in db.rows() if r["day"] == req.params["day"]]
    return {"units": sum(r["units"] for r in rows),
            "late_units": sum(r["units"] for r in rows if r["late"])}
"""
        }
    files = old.project(role)
    del files["metrics.py"]
    files["app/api/_metrics.py"] = old.module(role)
    files["app/api/totals.py"] = files["app/api/totals.py"].replace(
        "from metrics", "from app.api._metrics"
    )
    files[target(role)] = GOOD[role].replace(*BUGS[role])
    return files


def seed(dest):
    if dest.exists():
        return verify(dest)
    dest.mkdir(parents=True)
    state = initial()
    with closing(RentalWorld(dest, state)) as world:
        for role, sid in SIDS.items():
            world.register(sid, OWNERS[role][1])
            with world.store.open(sid, root=ROOT) as ws:
                # Existing implementation is on disk. No source pasted into history.
                for path, text in project(role).items():
                    ws.files.write(path, text)
                ws.index.commit("Import working report and existing integrations")
                say(ws, spec(role), says("The report and API are in place."))
                state["history"][sid] = list(conversation.index_of(ws).runs)
                state["databases"][sid] = DATA[role]
                for path, text in project(role).items():
                    assert ws.files.read(path).decode() == text
    return seal(dest, state)
