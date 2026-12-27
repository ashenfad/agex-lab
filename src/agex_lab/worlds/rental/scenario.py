"""One proprietor, independent requests. Only the active request goes to the model."""

from dataclasses import dataclass

DAY = "2027-04-05"
OTHER = "2027-04-06"
EMPTY = "2027-04-07"
OWNERS = {
    "staffing": ("hazel-tern", "Counter shifts", "shifts", "day"),
    "inventory": ("blue-finch", "Depot stock book", "stock", "as_of"),
    "reservations": ("quiet-heron", "Customer bookings", "bookings", "date"),
}
DISTRACTORS = {
    "lime-owl": (
        "Choir rota",
        "Keep a short note on choir shifts.",
        "rota.md",
        "Wednesday rehearsal. South door duty rotates weekly. No tickets.",
    ),
    "red-kite": (
        "Workshop supplies",
        "Write down our repair shop stock check.",
        "parts.md",
        "Workshop shelf counts are spare parts only. Inspect seals every Friday.",
    ),
}


@dataclass(frozen=True)
class Event:
    date: str
    role: str
    request: str
    rows: tuple

    def prompt(self):
        _, _, route, key = OWNERS[self.role]
        return (
            f"Business date {self.date}. {self.request} "
            + f"""Keep this a compact working web app with app/index.html. Let me view a selected date, add records and edit them. Display record IDs. Use an HTML date input id="day", initially {DAY}, and refresh on change.
Keep my file import contract. POST /api/{route} accepts one complete JSON record and upserts by unique string id. GET /api/{route}?{key}=YYYY-MM-DD returns that date's records as a JSON list with the original fields. GET /api/totals?{key}=YYYY-MM-DD returns the requested totals as a flat JSON object with numeric values, including zeros for an empty date. All dates are ISO. Use persistent db storage. Keep existing records intact. Leave sample data out of live storage."""
        )


def shift(id, site, start, end, pause, resume, certified, sick=False, day=DAY):
    return {
        "id": id,
        "day": day,
        "site": site,
        "start": start,
        "end": end,
        "pause": pause,
        "resume": resume,
        "certified": certified,
        "sick": sick,
    }


def stock(id, depot, sku, physical, damaged, held, as_of=DAY):
    return {
        "id": id,
        "as_of": as_of,
        "depot": depot,
        "sku": sku,
        "physical": physical,
        "damaged": damaged,
        "held": held,
    }


def booking(id, branch, item, units, pickup, due, deposit, cancelled=False, date=DAY):
    return {
        "id": id,
        "date": date,
        "branch": branch,
        "item": item,
        "units": units,
        "pickup": pickup,
        "due": due,
        "deposit": deposit,
        "cancelled": cancelled,
    }


EVENTS = (
    Event(
        "2027-01-05",
        "staffing",
        """Build a shift planner for my rental counters. A row has id, site (North or South), day, start, end, pause, resume (integer minutes after midnight, break within shift), certified and sick (booleans). Show daily totals: paid (minutes, subtract the full break, sick shifts earn zero).""",
        (
            shift("Ada", "North", 480, 1080, 600, 630, True),
            shift("Bea", "South", 540, 960, 660, 690, True),
            shift("Cy", "North", 480, 810, 600, 620, False, day=OTHER),
        ),
    ),
    Event(
        "2027-01-22",
        "staffing",
        """Show who's qualified to operate equipment and who's out sick. Keep paid and add certified (total working minutes of certified staff, excluding sickness and breaks) to the daily totals and page.""",
        (
            shift("Eli", "North", 540, 900, 650, 680, False),
            shift("Dan", "South", 480, 1080, 780, 810, True, True),
        ),
    ),
    Event(
        "2027-02-03",
        "inventory",
        """Make a stock book for my rental depots. Each count has id, as_of, depot (north-01 or south-02), sku (PUMP or LIFT), physical, damaged and held (nonnegative integer units). One count per depot, SKU and date. Damaged units are included in physical. Give me daily totals: physical and usable (physical minus damaged).""",
        (
            stock("stk1", "north-01", "PUMP", 6, 1, 0),
            stock("stk2", "south-02", "LIFT", 3, 0, 0),
            stock("stk3", "north-01", "LIFT", 7, 1, 0, OTHER),
        ),
    ),
    Event(
        "2027-02-19",
        "inventory",
        """Start tracking quarantine on the page. Held units are in physical but distinct from damaged. Change usable to physical minus damaged minus held. Keep physical and also report held in the daily totals.""",
        (
            stock("stk1", "north-01", "PUMP", 6, 1, 2),
            stock("stk4", "south-02", "PUMP", 2, 0, 1),
        ),
    ),
    Event(
        "2027-03-03",
        "reservations",
        """Build a booking desk for my rental customers. Each reservation has id, date, branch (N or S), item (pump or lift), units (positive integer), pickup and due (same-day integer minutes after midnight), deposit (integer cents) and cancelled (boolean, initially false). Show daily totals: units and deposits (sum in cents), both excluding cancellations.""",
        (
            booking("bk1", "N", "pump", 2, 610, 760, 2500),
            booking("bk2", "S", "lift", 2, 670, 880, 5000),
            booking("bk3", "N", "lift", 1, 540, 740, 3500, date=OTHER),
        ),
    ),
    Event(
        "2027-03-16",
        "staffing",
        """We need overtime on the page. Keep paid and certified as before. Add overtime to totals, the sum across shifts of paid minutes exceeding 480 per shift. One shift per worker per day.""",
        (
            shift("Cy", "North", 480, 810, 600, 620, False, True, OTHER),
            shift("Fran", "South", 800, 990, 840, 850, True),
        ),
    ),
    Event(
        "2027-03-27",
        "reservations",
        """Let me cancel a booking without deleting it and extend its due time. Keep units and deposits excluding cancellations. Add unit_minutes to the daily totals and page, the sum of units times (due minus pickup) for active bookings.""",
        (
            booking("bk1", "N", "pump", 2, 610, 940, 2500),
            booking("bk2", "S", "lift", 2, 670, 880, 5000, True),
            booking("bk4", "N", "pump", 2, 780, 990, 1000),
            booking("bk5", "S", "lift", 4, 670, 890, 7000),
        ),
    ),
)


def wanted(step):
    """Reconstruct user data independently, including updates to earlier IDs.
    The rows are the caller's own, to change as it likes."""
    result = {}
    for event in EVENTS[:step]:
        result.setdefault(event.role, {}).update({r["id"]: dict(r) for r in event.rows})
    return result


def totals(role, revision, rows):
    if role == "staffing":
        paid = [
            (0 if r["sick"] else r["end"] - r["start"] - r["resume"] + r["pause"])
            for r in rows
        ]
        result = {"paid": sum(paid)}
        if revision >= 2:
            result["certified"] = sum(t for r, t in zip(rows, paid) if r["certified"])
        if revision >= 3:
            result["overtime"] = sum(max(t - 480, 0) for t in paid)
    elif role == "inventory":
        physical = sum(r["physical"] for r in rows)
        result = {
            "physical": physical,
            "usable": physical - sum(r["damaged"] for r in rows),
        }
        if revision >= 2:
            result["held"] = sum(r["held"] for r in rows)
            result["usable"] -= result["held"]
    else:
        active = [r for r in rows if not r["cancelled"]]
        result = {
            "units": sum(r["units"] for r in active),
            "deposits": sum(r["deposit"] for r in active),
        }
        if revision >= 2:
            result["unit_minutes"] = sum(
                (r["due"] - r["pickup"]) * r["units"] for r in active
            )
    return result
