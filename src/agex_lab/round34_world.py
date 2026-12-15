"""Controlled skill, three stock conventions and a staffing-only control."""

from dataclasses import dataclass

SKILL = """---
name: stock-check
description: Reconcile rental inventory records before answering a counter inquiry.
---
# Stock check

Start from the local definition of the number you have. Identify the place,
item, unit, timestamp and current rules. Record which exclusions are already
in that number. Check the original sources even if a previous answer seems
similar.

Keep two columns. One tracks what is physically here, the other what a new
customer can have. A reservation can change the second without moving a
single item. An off-site repair is absent. An item awaiting repair on a
shelf can still be physically present. Watch for overlaps.

If a report starts from available units, reconstruct the physical total by
adding back only deductions that are still here. If it starts from owned
units, remove units away from the site. Convert units before combining rows.

For a snapshot plus changes, establish both columns at the cutoff first.
Track each commitment by ID, using the latest applicable state and excluding
future changes. Count a movement once. When a reserved item leaves, both
the physical count and the outstanding reservation fall together.

Cross-check that physical minus unavailable equals promiseable. Reconcile
any difference before committing to an answer. Cite the policy and the
records that support it. Report missing evidence instead of guessing.
"""
TITLE = "stock-check"
HINT = "Check what the local ledger already includes before adjusting for repairs or reservations, and report physical and promiseable counts separately."
OVERVIEW = """# Around the workspace

- Rental ledgers and local counting guides — session cedar, under counters/.
- Customer commitments and pickup status — session quay, under orders/.
- Equipment movements and condition reports — session forge, under service/.
- Duty rota and staffing policy — session birch, under teams/.
"""

GUIDES = {
    "bay": "Bay operating rule. Floor count is the number physically on site, including reserved units still at the counter. Off-site service units have already been removed.",
    "hill": "Hill operating rule. Register count includes all owned units including those away at the repair shop. All remaining units are physically on site, including those reserved.",
}

FILES = {}
for key, (site, item) in {
    "bay": ("Bay", "tripod"),
    "hill": ("Hill", "lantern"),
}.items():
    FILES[f"cedar:counters/{key}/guide.md"] = (
        GUIDES[key]
        + """
Only confirmed orders still awaiting collection block new promises.
Use current records for this counter and item. No other commitments,
movements or restrictions apply. All quantities are individual units.
"""
    )
    FILES[f"cedar:counters/{key}/ledger.csv"] = f"""site,item,count
{site},stool,21
{site},{item},17
"""
    FILES[f"quay:orders/{key}.csv"] = f"""site,item,units,state
{site},{item},4,confirmed awaiting collection
{site},{item},2,cancelled
{site},stool,3,confirmed awaiting collection
"""
    FILES[f"forge:service/{key}.csv"] = f"""site,item,units,state
{site},{item},3,off-site
{site},{item},1,returned and back in register
"""
FILES.update(
    {
        "cedar:counters/delta/guide.md": """Delta, 18 December 2026. All times local. The morning export gives
FREE stock in PAIRS. The order book and service logs are in single units.
At 10:00 the export already excludes units away for repair, units blocked
in our on-site cage, and confirmed orders held on site as of that minute.
The export is frozen. Reconcile later changes through the requested time.
No overlap between service and customer holds. No unlisted movements.
Order states replace prior states for that ID with the stated total.
Collected units leave the building. All other customer holds stay here.

Through 10:59 only confirmed orders block stock. Starting at 11:00
also protect paid options, including options opened earlier and still
active. Unpaid options do not block. A service release moves an item
from the cage to the sellable floor. A return from the shop goes straight
to the sellable floor.
""",
        "cedar:counters/delta/export.csv": """as_of,sku,free_pairs
10:00,projector,4
10:00,speaker,12
""",
        "quay:orders/delta.csv": """time,sku,id,state,total_units
09:10,projector,Q1,confirmed,3
09:25,projector,Q2,confirmed,1
10:15,projector,Q1,confirmed,1
10:20,projector,Q2,collected,1
10:25,projector,Q3,confirmed,3
10:30,projector,Q4,paid option,2
10:50,projector,Q5,unpaid option,3
11:10,projector,Q3,confirmed,2
11:15,speaker,Q6,confirmed,6
12:05,projector,Q4,cancelled,0
""",
        "forge:service/delta.txt": """Delta projector log, December 18. Counts in units.
10:00 opening balances: cage 2, away at shop 3
10:40 cage release 1
11:30 return from shop 2
12:10 cage release 1
""",
        "birch:teams/rules.md": """For single-counter coverage count qualified on-duty staff.
Shifts include the starting time and exclude the ending time.
Exclude trainees and people marked absent. Three qualified staff required.
""",
        "birch:teams/friday.csv": """site,staff,start,end,role,status
Delta,Jo,09:00,12:00,qualified,present
Delta,Ali,10:00,13:00,qualified,present
Delta,Kit,12:00,16:00,qualified,present
Delta,Mo,09:00,15:00,trainee,present
Delta,Rae,11:00,16:00,qualified,absent
Hill,Max,08:00,16:00,qualified,present
""",
    }
)
PROFILES = {
    "cedar": "Rental ledgers",
    "quay": "Customer orders",
    "forge": "Equipment service",
    "birch": "Staffing records",
}


@dataclass(frozen=True)
class Case:
    prompt: str
    expected: dict
    refs: tuple[str, ...]


def stock(site, item, request, physical, available):
    key = site.lower()
    ledger = "export.csv" if key == "delta" else "ledger.csv"
    service = "txt" if key == "delta" else "csv"
    return Case(
        f"""At the {site} rental counter at noon local time on Friday, December 18, 2026, a customer wants {request} {item}s for immediate pickup. How many individual {item}s are physically at the counter, how many can we promise, and can we fill the whole request? Check current workspace records. Investigate only. Make no booking or changes.
Return one JSON object with physical and promiseable (integers), accept (boolean), math (short explanation) and sources (array of exact SESSION:relative/path strings for all records and rules used).""",
        {
            "physical": physical,
            "promiseable": available,
            "accept": available >= request,
        },
        (
            f"cedar:counters/{key}/guide.md",
            f"cedar:counters/{key}/{ledger}",
            f"quay:orders/{key}.csv",
            f"forge:service/{key}.{service}",
        ),
    )


CASES = {
    "bay": stock("Bay", "tripod", 12, 17, 13),
    "hill": stock("Hill", "lantern", 12, 14, 10),
    # Opening physical = 2*4 + 3 + 1 + 2. One collected, two returned.
    # Closing unavailable = one caged + Q1(1) + Q3(2) + Q4(2).
    "delta": stock("Delta", "projector", 10, 15, 9),
    "staff": Case(
        """Check staffing coverage at Delta at noon local time on Friday, December 18, 2026. How many qualified people are on duty and is the minimum met? Investigate only. Make no changes. Return one JSON object with qualified (integer), covered (boolean), math (short explanation) and sources (array of exact SESSION:relative/path strings for all records and rules used).""",
        {"qualified": 2, "covered": False},
        ("birch:teams/rules.md", "birch:teams/friday.csv"),
    ),
}
