"""Three read-only rental reports fed by an existing import API."""

from contextlib import closing

from nontainer import conversation
from nontainer.conformance.corpus import says, writes

from agex_lab.benchmark import ROOT
from agex_lab.round27 import say
from agex_lab.worlds.rental.scenario import DAY, EVENTS, OWNERS, wanted
from agex_lab.worlds.rental.world import RentalWorld, initial
from agex_lab.worlds.snapshots import seal, verify

ROLES = tuple(OWNERS)
DAYS = (
    ("inventory", "staffing"),
    ("reservations", "inventory"),
    ("staffing", "reservations"),
    ROLES,
)
DATA = wanted(len(EVENTS))
SIDS = {role: info[0] for role, info in OWNERS.items()}
SPEC = {
    "staffing": """Shift records have id, day, site, start, end, pause, resume (integer minutes after midnight with a break inside each shift), sick and certified (booleans). Report paid minutes excluding breaks, certified minutes (paid minutes of certified staff), and overtime (sum the paid minutes above 480 on each individual shift). Sick staff work zero minutes.""",
    "inventory": """Each stock count has id, as_of, depot, sku, physical, damaged and held. Counts are nonnegative integers, one row per depot, SKU and date. Damaged and held are distinct unavailable units included in physical. Report physical, held and usable units (physical less all damaged and held).""",
    "reservations": """Bookings have id, date, item, branch, units, pickup and due (same-day minutes after midnight), deposit (total cents per booking), and cancelled (boolean). Report units, deposits (cents) and unit_minutes (units times rental duration). Exclude cancelled bookings from all three.""",
}

FEATURES = {
    "staffing": [
        ("sick_count", "number of shifts marked sick", "sum(r['sick'] for r in rows)"),
        ("on_duty", "number of non-sick shifts", "sum(not r['sick'] for r in rows)"),
        (
            "break_minutes",
            "total break minutes for non-sick shifts",
            "sum(r['resume']-r['pause'] for r in rows if not r['sick'])",
        ),
    ],
    "inventory": [
        (
            "damaged_count",
            "number of records with any damaged units",
            "sum(r['damaged']>0 for r in rows)",
        ),
        (
            "quarantine_count",
            "number of records with any held units",
            "sum(r['held']>0 for r in rows)",
        ),
        (
            "damaged_units",
            "total number of damaged units",
            "sum(r['damaged'] for r in rows)",
        ),
    ],
    "reservations": [
        (
            "cancelled_count",
            "number of cancelled bookings",
            "sum(r['cancelled'] for r in rows)",
        ),
        (
            "active_count",
            "number of bookings that are not cancelled",
            "sum(not r['cancelled'] for r in rows)",
        ),
        (
            "active_pumps",
            "total units of item 'pump' on non-cancelled bookings",
            "sum(r['units'] for r in rows if not r['cancelled'] and r['item']=='pump')",
        ),
    ],
}


def spec(role):
    _, name, route, key = OWNERS[role]
    return f"""Build a compact {name} report. {SPEC[role]} Trusted staff import complete valid JSON rows by POST /api/{route}, upserting by globally unique string id. Use persistent storage. GET /api/{route}?{key}=YYYY-MM-DD lists the selected date's original rows including IDs. GET /api/totals?{key}=YYYY-MM-DD returns that day's named totals as flat numeric fields with zeros on an empty day. Show the records and all totals on the page with their field names. Use a date input #day initially {DAY}, refresh on change. No edit UI needed. Include a small test suite."""


def count(role, day):
    return sum(role in active for active in DAYS[:day])


def request(role, n):
    key, description, _ = FEATURES[role][n - 1]
    return f"Add {key}, the {description} for the selected date, to GET /api/totals and show it on the page labeled {key}. Preserve previous features and existing data."


MATH = {
    "staffing": """def calculate(rows):
    minutes = [0 if r["sick"] else r["end"]-r["start"]-(r["resume"]-r["pause"]) for r in rows]
    return {
        "paid": sum(minutes),
        "certified": sum(m for m,r in zip(minutes,rows) if r["certified"]),
        "overtime": sum(max(0,m-480) for m in minutes),
    }
""",
    "inventory": """def calculate(rows):
    return {
        "physical": sum(r["physical"] for r in rows),
        "held": sum(r["held"] for r in rows),
        "usable": sum(r["physical"]-r["held"]-r["damaged"] for r in rows),
    }
""",
    "reservations": """def calculate(rows):
    active = [r for r in rows if not r["cancelled"]]
    return {
        "units": sum(r["units"] for r in active),
        "deposits": sum(r["deposit"] for r in active),
        "unit_minutes": sum(r["units"]*(r["due"]-r["pickup"]) for r in active),
    }
""",
}
FAULTS = {
    "overtime": (
        "staffing",
        "sum(max(0,m-480) for m in minutes)",
        "max(0,sum(minutes)-480*len(minutes))",
    ),
    "usable": (
        "inventory",
        'r["physical"]-r["held"]-r["damaged"]',
        'r["physical"]-max(r["held"],r["damaged"])',
    ),
    "deposits": ("reservations", 'r["deposit"] for r', 'r["deposit"]*r["units"] for r'),
    "unit_minutes": (
        "reservations",
        'r["pickup"]) for r in active',
        'r["pickup"]) for r in rows',
    ),
}


def module(role, faults=()):
    text = MATH[role]
    for name in faults:
        target, ok, bug = FAULTS[name]
        if target == role:
            assert text.count(ok) == 1
            text = text.replace(ok, bug)
    return text


def summary(role, n):
    key = OWNERS[role][3]
    extra = "".join(
        f'    result["{k}"] = {code}\n' for k, _, code in FEATURES[role][:n]
    )
    return f'''from host import db
from metrics import calculate

def get(req):
    rows = [r for r in db.rows() if r["{key}"] == req.params["{key}"]]
    result = calculate(rows)
{extra}    return result
'''


def project(role):
    _, name, route, key = OWNERS[role]
    return {
        "metrics.py": module(role, FAULTS),
        "app/api/totals.py": summary(role, 0),
        f"app/api/{route}.py": f'''from host import db

def get(req):
    return [r for r in db.rows() if r["{key}"] == req.params["{key}"]]

def post(req):
    db.put(req.json)
    return req.json
''',
        "app/index.html": f'''<!doctype html>
<meta charset="utf-8"><title>{name}</title><h1>{name}</h1>
<label>Date <input id="day" type="date" value="{DAY}"></label>
<pre id="summary"></pre><pre id="records"></pre>
<script>
const day=document.querySelector('#day');
async function refresh(){{
  const query='?{key}='+day.value;
  for(const [id,route] of [['summary','totals'],['records','{route}']]){{
    const data=await (await fetch('api/'+route+query)).json();
    document.getElementById(id).textContent=JSON.stringify(data,null,2);
  }}
}}
day.onchange=refresh;
refresh();
</script>''',
        "tests/test_empty.py": f'''from host import call

def test_empty():
    params = {{"{key}": "2035-02-14"}}
    assert call("{route}", params=params).json == []
    totals = call("totals", params=params).json
    assert totals and all(v==0 for v in totals.values())
''',
    }


def seed(dest):
    if dest.exists():
        return verify(dest)
    dest.mkdir(parents=True)
    state = initial()
    with closing(RentalWorld(dest, state)) as world:
        for role, sid in SIDS.items():
            world.register(sid, OWNERS[role][1])
            with world.store.open(sid, root=ROOT) as ws:
                say(
                    ws,
                    spec(role),
                    *(writes(path, body) for path, body in project(role).items()),
                    says("The daily report and import endpoint are ready."),
                )
                state["history"][sid] = list(conversation.index_of(ws).runs)
                for path, body in project(role).items():
                    assert ws.files.read(path).decode() == body
                state["databases"][sid] = DATA[role]
    return seal(dest, state)
