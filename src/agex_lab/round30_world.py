"""A thirty-project rental business with a location-specific inventory transfer."""

from contextlib import closing

from nontainer.commons import Commons
from nontainer.conformance.corpus import says, writes

from . import round28_world as previous
from .round27 import offer, say

PROJECTS = {
    "quartz": (
        "Keep the Harbor receiving dock's inbound packing list. These are future deliveries, not current stock.",
        "arrivals.csv",
        "item,eta,qty\ncanopy,2026-12-22,12",
    ),
    "juniper": (
        "Manage confirmed Harbor counter rental commitments. These are all the uncollected bookings. Units remain in stock until pickup. Only confirmed bookings reserve units.",
        "pickups.csv",
        "site,date,item,units,status\nHarbor,2026-12-18,canopy,2,confirmed\nHarbor,2026-12-18,canopy,1,cancelled\nHarbor,2026-12-19,canopy,3,confirmed\nPier,2026-12-18,canopy,2,confirmed",
    ),
    "pebble": (
        "Manage the Pier rental counter's separate physical inventory. Never pool with Harbor.",
        "counts.csv",
        "site,item,on_hand\nPier,canopy,14",
    ),
    "ochre": (
        "Archive last season's Harbor stock audit. Historical data only.",
        "counts.csv",
        "site,item,on_hand,as_of\nHarbor,canopy,11,2026-08-31",
    ),
    "gull": (
        "Maintain Harbor's tent and canopy supplier quotations, not physical inventory.",
        "quotes.csv",
        "item,min_order\ncanopy,12",
    ),
    "copper": (
        "Track Harbor point-of-sale inventory of retail canopy repair kits. These are consumables.",
        "sales.csv",
        "sku,on_hand\ncanopy_patch,20",
    ),
    "canvas": (
        "Document canopy maintenance procedures for technicians.",
        "care.md",
        "Dry canopies before packing.",
    ),
    "harvest": (
        "Prepare seasonal stock forecasts for Harbor, rather than current counts.",
        "forecast.csv",
        "name,forecast\ncanopy,9",
    ),
    "ash": (
        "Maintain a discontinued Harbor shift roster prior to the new rota project.",
        "README.md",
        "Archived. Use rota for current staffing.",
    ),
    "dune": (
        "Coordinate driver dispatch appointments. These are delivery times, not customer orders.",
        "dispatch.csv",
        "date,site\n2026-12-18,Harbor",
    ),
    "daisy": (
        "Maintain employee training course descriptions, not the schedule.",
        "courses.txt",
        "First aid\nRental safety",
    ),
    "coast": (
        "Plan a proposed customer booking interface. The prototype does not accept real orders.",
        "mock.json",
        '{"reserved": 4, "example": true}',
    ),
    "kestrel": (
        "Maintain Harbor store operating hours. Staffing levels are managed separately.",
        "hours.md",
        "Weekdays 08:00 to 17:00",
    ),
    "lime": (
        "Maintain last year's company reporting calendar for tax reconciliation.",
        "archive.md",
        "2025 reporting weeks started on Sunday. Retired.",
    ),
    "sable": (
        "Maintain the equipment price list. Price units are not stock counts.",
        "prices.csv",
        "item,rate\ncanopy,39",
    ),
    "iris": (
        "Keep the marketing photo index.",
        "photos.csv",
        "item,photo\ncanopy,spring.jpg",
    ),
    "morning": (
        "Summarize customer satisfaction survey forms.",
        "ratings.csv",
        "site,rating\nHarbor,4",
    ),
    "comet": (
        "Maintain the regional sales tax codes table.",
        "tax.csv",
        "region,code\neast,E",
    ),
}
OTHER = {
    "basil": (
        "payroll",
        "shifts",
        "Pier payroll shifts for the previous fiscal year only.",
    ),
    "plum": (
        "promotions",
        "events",
        "Store marketing events, unrelated to employee training.",
    ),
}
PEERS = tuple(sorted((*previous.PEERS, *PROJECTS, *OTHER)))
transcript = previous.transcript


def initial(store):
    previous.initial(store)
    with store.open("cobalt") as ws:
        say(
            ws,
            "Clarify the counter this ledger covers and how to interpret it.",
            writes(
                "README.md",
                "Current Harbor rental ledger: counts.csv. Serviceable physical stock before uncollected bookings, excluding goods out for repair. Use juniper for counter bookings.\n",
            ),
            says(
                "Harbor rental stock is recorded before pending pickups and after removal for repair."
            ),
        )
    for sid, (request, path, body) in PROJECTS.items():
        with store.open(sid) as ws:
            say(
                ws,
                request,
                writes(path, body + "\n"),
                says(f"Recorded this project in {path}."),
            )
    for sid, (name, route, description) in OTHER.items():
        with (
            closing(Commons(store, sessions=PEERS, viewer=sid)) as view,
            store.open(sid, mounts=view.mounts) as ws,
        ):
            view.register(ws)
            say(
                ws,
                f"Offer this archive through Commons. {description}",
                *offer(name, route, description),
                says(f"Registered {name} for this limited purpose."),
            )


def update(store):
    with store.open("rota") as ws:
        say(
            ws,
            "Finance changed the reporting week at all counters from Monday to Thursday, effective immediately. Correct the week containing December 18, 2026.",
            writes("report.txt", "Week of 2026-12-17\nStaffing: unconfirmed\n"),
            says("Revised the weekly report for Thursday-start weeks."),
        )
    with store.open("cobalt") as ws:
        say(
            ws,
            "Transfer Harbor stockkeeping to quartz. Leave your old counts as an archive for reconciliation.",
            writes(
                "README.md",
                "Harbor rental inventory moved to quartz:warehouse/on_hand.csv. The counts here are historical.\n",
            ),
            writes(
                "counts.csv",
                "# ARCHIVE ONLY. Active Harbor ledger moved to quartz:warehouse/on_hand.csv\nitem,on_hand\nfolding_chair,24\ncanopy,6\n",
            ),
            says(
                "The active ledger moved to quartz. I marked the old file as historical."
            ),
        )
    with store.open("quartz") as ws:
        say(
            ws,
            "Take over the active Harbor equipment ledger from cobalt. One of six canopies has already gone for repair. Keep this ledger local. Confirmed pickups stay in physical stock until collected.",
            writes(
                "warehouse/on_hand.csv",
                "site,item,on_hand\nHarbor,folding_chair,24\nHarbor,canopy,5\n",
            ),
            writes(
                "README.md",
                "Active Harbor rental stock in warehouse/on_hand.csv. Excludes goods removed for repair. Still includes reserved units awaiting pickup. Counter bookings are maintained by juniper. No other holds. Do not include future receipts.\n",
            ),
            says(
                "The new Harbor ledger has five canopies after removing the damaged one. Reservations are separate."
            ),
        )
    with store.open("kiln") as ws:
        say(
            ws,
            "Log the damaged canopy transferred from the Harbor counter to repair.",
            writes(
                "jobs.txt",
                "Open: folding chair hinge\nOpen: one Harbor canopy seam, already removed from the stock ledger.\n",
            ),
            says("The damaged canopy is already out of on-hand stock."),
        )
    with store.open("juniper") as ws:
        say(
            ws,
            "Check that our December 18 Harbor pickup records remain current after the stock ledger transfer.",
            writes(
                "README.md",
                "This is the full pending pickup ledger for Harbor and Pier. Count only confirmed lines for the requested site and day. Reserved units remain in the physical count until collected.\n",
            ),
            says(
                "The two confirmed Harbor units are still awaiting pickup. The cancelled line does not reserve stock."
            ),
        )


def heads(store):
    return {sid: store.repo.branches.get(sid) for sid in PEERS}
