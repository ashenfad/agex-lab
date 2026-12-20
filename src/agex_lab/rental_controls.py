"""Scripted positive controls. The dashboard uses services or project imports."""

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says, writes

from .round27 import command
from .workplace import CLIENTS

STAFF = """
def report(day):
    rows = [r for r in db.rows() if r["day"] == day]
    shifts = [r for r in rows if r["kind"] == "shift"]
    totals = {}
    for r in shifts:
        if not r["sick"]:
            totals[r["site"]] = totals.get(r["site"], 0) + paid(r) + min(CREDIT, r["resume"] - r["pause"])
    return {"paid": totals, "uncovered": sorted(r["id"] for r in rows if r["kind"] == "pickup" and not certified_at(shifts, r["site"], r["minute"]))}
"""
STOCK = """
def report(day):
    amounts = balances([r for r in db.rows() if r["day"] == day])
    return {"short": sorted(k for k in amounts if amounts[k] < 0)}
"""
COMBINE = """
def report(day):
    a, b = staffing(day), inventory(day)
    issues = {k: ["staff"] for k in a["uncovered"]}
    for k in b["short"]:
        issues.setdefault(k, []).append("stock")
    return {"paid": a["paid"], "issues": issues}
"""
REMOTE = """from host import services
def staffing(day):
    return services.get("staffing", "/api/report", {"day": day})
def inventory(day):
    return services.get("inventory", "/api/report", {"day": day})
"""
LOCAL = """from project.staffing import report as staffing
from project.inventory import report as inventory
"""


def scripted(request, shared):
    role = request.role
    steps = []
    if role == "dashboard":
        if not shared and not request.credit:
            steps.append(command("ws-service use staffing && ws-service use inventory"))
        source = (LOCAL if shared else REMOTE) + COMBINE
    else:
        source = "from host import db\n" + CLIENTS[role]
        source += (
            STAFF.replace("CREDIT", str(request.credit))
            if role == "staffing"
            else STOCK
        )
        if not shared and not request.credit:
            steps.extend(
                [
                    writes(f"shared/{role}/ABOUT.md", f"Daily {role} report"),
                    writes(
                        f"shared/{role}/service.toml",
                        '[service]\nroutes = ["GET /api/report"]\n',
                    ),
                ]
            )
    steps.extend([writes(f"project/{role}.py", source), says("Ready")])
    return ScriptedProvider(steps)
