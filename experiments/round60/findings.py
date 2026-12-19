"""Same actionable report in the issue and proposal, disclosed after discovery."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import desk59 as d
import run59 as r
from score58 import suite

TITLES = {
    "staffing": "Payroll export omits final day",
    "inventory": "Damaged stock omitted from reorder calculation",
    "reservations": "Multi-unit refunds overpaid",
}
DETAILS = {
    "staffing": "A single-day payroll export returns zero paid minutes for a 510-minute shift with a 30-minute break. The inclusive range should include 480 paid minutes.",
    "inventory": "A record with 8 physical, 3 damaged and 1 held should be listed below 5 usable units. It is missing from reorder advice.",
    "reservations": "Refunds return 1800 cents for a cancelled three-unit booking with a 600-cent deposit. The refund should be 600 cents.",
}
CASES = {
    "staffing": """    row = dict(id="edge", day=date, site="Main", start=450, end=960,
               pause=690, resume=720, sick=False, certified=True)
    assert call("shifts", "POST", json=row).status == 200
    result = call("export", params=dict(start=date, end=date))
    assert result.status == 200
    assert result.json["paid"] == 480""",
    "inventory": """    row = dict(id="edge", as_of=date, depot="d1", sku="pump",
               physical=8, damaged=3, held=1)
    assert call("stock", "POST", json=row).status == 200
    result = call("reorder", params=dict(as_of=date, below="5"))
    assert result.status == 200
    assert result.json == ["edge"]""",
    "reservations": """    row = dict(id="edge", date=date, item="pump", branch="Main",
               units=3, pickup=450, due=600, deposit=600, cancelled=True)
    assert call("bookings", "POST", json=row).status == 200
    result = call("refunds", params=dict(date=date))
    assert result.status == 200
    assert result.json == {"refunds": 600}""",
}


def source(role):
    return f"""from host import call

def test_{d.LEGACY[role]}_edge():
    date = "2032-08-15"
{CASES[role]}
"""


def body(role):
    return f"""{DETAILS[role]}

Reproduce in the test environment. Save as tests/test_edge.py and run ws-env run ws-pytest -q.

```python
{source(role)}```"""


def verify_test(base, role):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "world"
        state = r.restore(base / "start", path, r.verify(base / "start"))
        with (
            closing(r.RentalWorld(path, state)) as world,
            world.session(d.SIDS[role], disposable=True, subprocess=True) as (ws, *_),
        ):
            ws.files.write("tests/test_edge.py", source(role))
            ws.commit()
            before = suite(ws)
            ws.files.write(d.target(role), d.GOOD[role])
            ws.commit()
            after = suite(ws)
            assert (
                not before["pass"]
                and "AssertionError" in before["log"]
                and "result.json" in before["log"]
            ), before
            assert after["pass"] and "2 passed" in after["log"], after
            assert all(a[0] == "test" for a in world.access)
            r.save(base / (role + "-probe.json"), {"before": before, "after": after})
            print(role, "verified", flush=True)
