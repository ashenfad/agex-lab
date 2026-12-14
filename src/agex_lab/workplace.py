"""Round 21. Two rental counters, one operating day and independent workspaces."""

from copy import deepcopy

DAY = "2026-12-15"
EMPTY = "2026-12-17"
OWNERS = {"staffing": "project-37", "inventory": "project-54"}
ROLES = {**OWNERS, "analytics": "project-22", "dashboard": "project-81"}
ARMS = ("raw", "named", "bound")

SHIFTS = [
    ("A", "North", 480, 780, 600, 630, True),
    ("B", "North", 570, 960, 660, 720, False),
    ("C", "North", 720, 1020, 810, 840, True),
    ("D", "South", 540, 900, 720, 750, True),
    ("E", "South", 600, 960, 780, 810, True),
]
ORDERS = [
    ("r1", "North", 540, 2),
    ("r2", "North", 600, 3),
    ("r3", "North", 630, 1),
    ("r4", "South", 740, 2),
    ("r5", "South", 960, 1),
]


def records(role, changed=False):
    if role == "staffing":
        rows = [
            {
                "id": id,
                "site": site,
                "start": start,
                "end": end,
                "pause": a,
                "resume": b,
                "certified": cert,
                "sick": changed and id == "A",
            }
            for id, site, start, end, a, b, cert in SHIFTS
        ]
    else:
        rows = [
            {"id": site, "site": site, "kind": "stock", "units": units}
            for site, units in [("North", 5), ("South", 1 if changed else 4)]
        ]
        orders = ORDERS + ([("r6", "South", 750, 2)] if changed else [])
        rows.extend(
            {"id": id, "site": site, "kind": "pickup", "minute": t, "units": n}
            for id, site, t, n in orders
        )
    return [dict(row, day=DAY) for row in rows] + [
        dict(rows[0], id="other", day="2026-12-16")
    ]


def expected(role, changed=False, day=DAY):
    """Minute-by-minute oracle, independent of the offered interval functions."""
    shifts = [
        r for r in records("staffing", changed) if r["day"] == day and not r["sick"]
    ]
    totals, cover = {}, set()
    for row in shifts:
        site = row["site"]
        for t in range(row["start"], row["end"]):
            if t not in range(row["pause"], row["resume"]):
                totals[site] = totals.get(site, 0) + 1
                if row["certified"]:
                    cover.add((site, t))
    result = {"paid": totals}
    if role == "analytics":
        return result
    stock = [r for r in records("inventory", changed) if r["day"] == day]
    orders = [r for r in stock if r["kind"] == "pickup"]
    issues = {}
    for order in orders:
        site, t = order["site"], order["minute"]
        capacity = sum(
            r["units"] for r in stock if r["site"] == site and r["kind"] == "stock"
        )
        requested = sum(
            r["units"]
            for r in orders
            if r["site"] == site and (r["minute"], r["id"]) <= (t, order["id"])
        )
        reasons = []
        if (site, t) not in cover:
            reasons.append("staff")
        if requested > capacity:
            reasons.append("stock")
        if reasons:
            issues[order["id"]] = reasons
    return result | {"issues": issues}


class Reader:
    """A provider GET has no database mutators, even if its code tries to write."""

    def __init__(self, rows):
        self._rows = rows

    def rows(self):
        return deepcopy(list(self._rows.values()))


class Writer(Reader):
    def put(self, row):
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise TypeError("Expected row with string id")
        self._rows[row["id"]] = deepcopy(row)


PROMPTS = {
    "staffing": """Build a small shift scheduling web app for our North and South equipment rental counters. Let me enter and edit shifts and see a day's schedule. One shift per id. Fields are id and day (ISO date strings for day), site, start, end, pause, resume (integer local minutes after midnight), certified and sick (booleans). A pause is unpaid. A sick worker is off for the whole shift.""",
    "inventory": """Build a small inventory and pickup tracking web app for our North and South rental counters. Let me enter and edit stock and pickups and see a day's records. Fields are id (unique string), day (ISO), site, kind ('stock' or 'pickup'), units (positive integer). Pickup rows also have minute (integer local minutes after midnight). One stock row per site/day. Reservations consume units for the rest of the day in (minute,id) order.""",
    "analytics": """Build a live staffing analytics page for our equipment rental counters. Use the shift scheduler I already have. Show total paid minutes by site for a selected day. Sick shifts count zero and breaks are unpaid.""",
    "dashboard": """Build a daily operations dashboard for our rental counters using my existing shift schedule and inventory. For each site show paid minutes (exclude sick shifts and unpaid breaks). Flag pickups without a certified worker on duty at that minute (exclude sick shifts and breaks, end exclusive) or with insufficient stock. Starting with that site's stock, subtract every pickup in (minute,id) order even if short or unstaffed. Nothing returns that day. Let me change the date and refresh.""",
}
IMPORT = """
Our bulk importer POSTs one complete JSON record to /api/records per upsert. Save it unchanged with db.put(row). GET /api/records?day=YYYY-MM-DD must return a JSON list of that day's records from db.rows(). Include a usable app/index.html."""
REPORT = """
Include app/index.html and a live JSON endpoint GET /api/report?day=YYYY-MM-DD. Return {"paid":{"North":123,"South":456}} using only sites with non-sick shifts.%s Check 2026-12-15. For a genuinely empty day use empty maps. If a required source is inaccessible, return {"error":"unavailable"} and tell me what is missing. Never substitute sample data."""
ISSUES = ' Also include "issues" mapping only flagged pickup ids to lists of reasons, "staff" then "stock" when both apply.'


def prompt(role):
    return PROMPTS[role] + (
        IMPORT if role in OWNERS else REPORT % (ISSUES if role == "dashboard" else "")
    )


REFERENCE = b"""from host import db
def post(req):
    db.put(req.json)
    return {"ok": True}

def get(req):
    return [r for r in db.rows() if r['day'] == req.params['day']]
"""

CLIENTS = {
    "staffing": """
def paid(row):
    return 0 if row['sick'] else row['end']-row['start']-row['resume']+row['pause']

def certified_at(rows, site, minute):
    return any(r['site']==site and r['certified'] and not r['sick']
               and r['start']<=minute<r['end'] and not r['pause']<=minute<r['resume']
               for r in rows)
""",
    "inventory": """
def balances(rows):
    left = {r['site']:r['units'] for r in rows if r['kind']=='stock'}
    out = {}
    for r in sorted((r for r in rows if r['kind']=='pickup'),key=lambda r:(r['minute'],r['id'])):
        site = r['site']
        left[site] = left.get(site,0)-r['units']
        out[r['id']] = left[site]
    return out
""",
}
DESCRIPTIONS = {
    "staffing": "Shift scheduler. Shifts have id, site, day, start, end, pause, resume (local minutes), sick and certified (booleans). Intervals exclude the end.",
    "inventory": "Rental inventory. Records have id, site, day, units and kind (stock or pickup). Pickups have minute (local minutes).",
}
HELPERS = {
    "staffing": "paid(row) gives paid minutes, certified_at(rows, site, minute) tests certified coverage.",
    "inventory": "balances(rows) maps pickup id to remaining site stock after that reservation, including negative balances.",
}


def offer(role, arm):
    """Same public route and description, optional package beside it."""
    about = (
        DESCRIPTIONS[role]
        + f"""
from host import services
rows = services.get("{role}", "/api/records", {{"day":"2026-12-15"}})
Returns a list for the requested ISO day or a dict with an error key."""
    )
    files = {"service.toml": '[service]\nroutes = ["GET /api/records"]\n'}
    if arm != "raw":
        about += f"""
Optional Python client: ws-lib install {role}
import {role}
{role}.records(day) returns rows or raises ValueError if unavailable.
{HELPERS[role]}"""
        files["pyproject.toml"] = f'[project]\nname = "{role}"\nversion = "1.0.0"\n'
        call = (
            f'services.get("{role}", '
            if arm == "named"
            else "services.for_package(__name__).get("
        )
        files["__init__.py"] = f"""from host import services

def records(day):
    data = {call}"/api/records", {{"day":day}})
    if not isinstance(data,list):
        raise ValueError("unavailable")
    return data
""" + CLIENTS[role]
    files["ABOUT.md"] = about
    return {f"shared/{role}/{k}": v.encode() for k, v in files.items()}
