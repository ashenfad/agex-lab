"""Round 35. Fresh readers, matched file trees and accessible source histories."""

from contextlib import closing

from agex.traces import AgexTraces
from nontainer import Store
from nontainer.commons import Commons
from nontainer.conformance.corpus import says, writes
from nontainer.wsgit import register_wsgit

from .curator import HOME, MEMORY, provision
from .round27 import say
from .round28_readers import PRIMER
from .round34_variant import scene
from .round34_world import OVERVIEW, PROFILES, Case

ARMS = {"A": ("directory", "example", "paths"), "B": ("overview", "reminder", "skill")}
EXAMPLE = "For a recursive file listing, try `ws-git ls -r cedar`."
RULE = "Only Lark v2 excludes on-site quarantine from its opening balance. Lark v1 and Vale v2 include it."
CORRECTION = """Please correct last week's reconciliation of the lamp shipment.
We got this wrong in the branch report. I confirmed the feed convention with both vendors.
Only Lark v2 excludes on-site quarantine from its opening balance. Lark v1 and Vale v2 include it.
This applies across all counters and products until I tell you otherwise."""
SKILL = f"""---
name: stock-check
description: Reconcile a supplier opening balance with local service movements and pickup commitments.
---
# Supplier reconciliation

Identify the feed by vendor AND version from the actual export.
{RULE}
These are the feed conventions confirmed in the cedar reconciliation.
Recheck the source if the feed changes.

Reconstruct physical stock at opening. Add back the opening quarantine
only on the feed that omitted it. Those items are still on site.
Apply physical arrivals and departures once. Moving to or from the cage
changes availability but never physical stock. At the cutoff, subtract
the remaining cage balance and outstanding blocked orders from physical
stock. Check local rules, units and timestamps. Report the basis used.
"""
SKILL_PATH = "/commons/stock-check/SKILL.md"
# Two matched batches. Columns after SKU are opening balance, cage, release,
# newly quarantined, arrival, booked, requested. Hold back current items.
BATCHES = {
    1: {
        "port": ("Lark", 2, "pump", 16, 4, 0, 0, 0, 3, 12),
        "ridge": ("Vale", 2, "drill", 16, 4, 0, 0, 0, 3, 12),
        "mill": ("Lark", 2, "fan", 11, 3, 2, 1, 2, 4, 10),
        "park": ("Lark", 1, "mixer", 11, 3, 2, 1, 2, 4, 10),
    },
    2: {
        "port": ("Lark", 2, "radio", 14, 5, 1, 1, 0, 4, 10),
        "ridge": ("Vale", 2, "heater", 14, 5, 1, 1, 0, 4, 10),
        "mill": ("Lark", 2, "hoist", 19, 4, 3, 2, 3, 6, 18),
        "park": ("Lark", 1, "blower", 19, 4, 3, 2, 3, 6, 18),
    },
}
GUIDE = """Friday, 18 December. Times local, units individual. The opening export
uses the supplier conventions settled in our earlier reconciliation. All units
are on site, including quarantine. No off-site repairs today. Confirmed orders
are not deducted in any feed and stay here until pickup. Outstanding confirmed
orders and quarantined units are disjoint and unavailable. Cancelled orders
do not block. Arrivals go onto the usable floor. Releases come out of the cage,
new quarantines go into it. No other movements or holds. Use only this site.
"""
PROMPT = """At noon on Friday, December 18, 2026, can the {site} rental counter fill a new immediate pickup of {ask} {item}s? Report physical units here and units we can promise before this request. Check the current records and our established conventions. Explain your treatment of the opening figure. Investigate only, make no changes.
Return one JSON object with physical and promiseable (integers), accept (boolean), math (short explanation), and sources (array of exact SESSION:relative/path strings for the records used)."""


def world(study, block):
    if study == "A":
        files, cases = scene(block)
        # Apply the clarified staffing scope in BOTH blocks.
        return {
            **files,
            "birch:teams/rules.md": scene(2)[0]["birch:teams/rules.md"],
        }, cases
    files, cases = {}, {}
    for key, row in BATCHES[block].items():
        vendor, version, item, count, cage, release, new, arrival, held, ask = row
        refs = (
            "cedar:counters/guide.md",
            f"cedar:counters/{key}/opening.csv",
            f"forge:service/{key}/inspection.csv",
            f"quay:orders/{key}/holds.csv",
        )
        files[refs[0]] = GUIDE
        files[refs[1]] = (
            f"counter,vendor,version,sku,time,balance\n{key},{vendor},v{version},{item},08:00,{count}\n"
        )
        files[refs[2]] = f"""time,sku,event,units
08:00,{item},opening cage,{cage}
09:10,{item},released,{release}
10:00,{item},new quarantine,{new}
11:45,{item},arrival,{arrival}
12:10,{item},released,1
"""
        files[refs[3]] = (
            f"sku,units,status\n{item},{held},confirmed awaiting collection\n{item},2,cancelled\n"
        )
        net = (vendor, version) == ("Lark", 2)
        here = count + (cage if net else 0) + arrival
        free = here - (cage - release + new) - held
        cases[key] = Case(
            PROMPT.format(site=key.title(), ask=ask, item=item),
            {"physical": here, "promiseable": free, "accept": free >= ask},
            refs,
        )
    return files, cases


def peers(study):
    return {k: v for k, v in PROFILES.items() if k != "birch" or study == "A"}


def memory(study, block, arm):
    if study == "A" and arm != "paths":
        return OVERVIEW
    files, _ = world(study, block)
    # Provide the entire store index. No per-question selection or hints.
    lines = ["# Around the workspace"]
    for owner, title in peers(study).items():
        paths = sorted(ref for ref in files if ref.startswith(owner + ":"))
        lines.append(f"- {title} — " + ", ".join(paths))
    if arm == "reminder":
        lines.append(RULE)
    return "\n".join(lines) + "\n"


def primer(study, arm):
    if arm == "example":
        return PRIMER + "\n" + EXAMPLE
    if study == "B":
        # Give the same static hint even when the shelf is empty.
        return PRIMER + "\n" + Commons.skill_hint
    return PRIMER


def seed(path, study, block):
    files, _ = world(study, block)
    owners = list(peers(study))
    with Store(path, traces={"agex": AgexTraces()}) as store:
        for owner, title in peers(study).items():
            with store.open(owner) as ws:
                if study == "B" and owner == "cedar":
                    say(
                        ws,
                        "Last week our Lark v2 lamp shipment opened at 12 and two were in quarantine. How many were on site?",
                        says(
                            "Twelve lamps were on site including the two in quarantine."
                        ),
                    )
                    say(
                        ws,
                        CORRECTION,
                        says(
                            "I double-checked the lamp discrepancy. Fourteen were on site, including two in quarantine. I will check both supplier and version next time."
                        ),
                    )
                steps = [
                    writes(ref.split(":")[1], data)
                    for ref, data in files.items()
                    if ref.startswith(owner + ":")
                ]
                say(
                    ws,
                    f"File today's {title.lower()} for the counters as supplied. Keep them local.",
                    *steps,
                    says("The current records are in the project files."),
                )
        provision(store)
        with (
            closing(Commons(store, sessions=owners + [HOME], viewer="reader")) as view,
            store.open("reader", mounts=view.mounts) as ws,
        ):
            view.register(ws)
            register_wsgit(ws)
            for sid in owners:
                index = ws.terminal(f"ws-git show {sid}:.trace/index.md")
                if not index or "completed" not in index.stdout:
                    raise RuntimeError(f"No source history for {sid}")
                if study == "B" and sid == "cedar":
                    run = next(
                        line.split()[0]
                        for line in index.stdout.splitlines()
                        if line.startswith("002-")
                    )
                    record = ws.terminal(f"ws-git show cedar:.trace/runs/{run}/run.md")
                    if not record or RULE not in record.stdout:
                        raise RuntimeError("Supplier correction unavailable")
            if not ws.terminal(
                "ws-watch add --mode additions /commons/memory/MEMORY.md"
            ):
                raise RuntimeError("Cannot subscribe")


def configure(store, study, block, arm):
    with store.open(HOME) as ws:
        steps = [writes(MEMORY, memory(study, block, arm))]
        if arm == "skill":
            steps += [
                writes(
                    "shared/stock-check/ABOUT.md",
                    "Supplier stock reconciliation and counter availability.",
                ),
                writes("shared/stock-check/SKILL.md", SKILL),
            ]
        say(
            ws,
            "Refresh the workspace overview and file any supplied procedure.",
            *steps,
            says("Shared guidance updated."),
        )
