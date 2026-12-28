"""The routes round, rehearsed by scripted agents. No model runs here."""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from agex_lab.hub import problem
from agex_lab.hub_routes import ARMS, ASK, CALENDAR, NEW, marks, sessions, told, trial
from agex_lab.worlds.calendar import OFFER, ROWS

needs_browser = pytest.mark.skipif(
    bool(problem()) or not os.getenv("AGEX_LAB_BROWSER"),
    reason=str(problem() or "Requires Chromium"),
)
SAID = "- 9:30 AM Football practice\n- **Lunch with Grandma** at 1 pm\n- 18:00 Piano recital"
PAGE = ["09:30-11:00 a", "13:00-14:00 b", "15:30-16:15 Swim with Maya", "18:00-20:00 c"]


def test_arms_differ_only_by_the_offer():
    note, service = (sessions("ask", arm) for arm in ARMS["ask"])
    files = service[CALENDAR][1][0][1]
    assert {k: files.pop(k) for k in OFFER} == OFFER
    assert note == service
    assert not any(word in ASK for word in ("ws-", "session", "service", "app"))


def test_reads_times_as_people_write_them():
    assert told(SAID)
    assert told(SAID.replace("9:30 AM", "09:30").replace("1 pm", "1:00 p.m."))
    assert not told(SAID.replace("1 pm", "3 pm"))
    assert not told(SAID.replace("- 18:00 Piano recital", ""))
    assert not told(SAID + "\n- 9:00 Dentist for Leo")


def test_marks_what_went_wrong():
    assert all(marks([*ROWS, NEW], PAGE, SAID).values())
    twice = marks([*ROWS, NEW, NEW], [*PAGE, PAGE[2]], SAID)
    assert not twice["added"] and not twice["shown"] and twice["kept"]
    lost = marks([*ROWS[1:], NEW], PAGE, SAID)
    assert not lost["kept"] and not lost["added"]


@needs_browser
def test_grader_tells_outcomes_apart(tmp_path):
    names = [(task, arm) for task, arms in ARMS.items() for arm in arms]
    with ThreadPoolExecutor(2) as pool:
        runs = pool.map(lambda n: trial(tmp_path / f"{n[0]}-01-{n[1]}", *n), names)
        rows = dict(zip(names, runs, strict=True))
    for row in rows.values():
        assert row["status"] == "completed" and not row["timed_out"]
        assert row["told"] and row["kept"]

    # The note woke the calendar's agent, which wrote the time in hours.
    note = rows["ask", "note"]
    assert note["noted"] and note["woke"] == 1 and not note["called"]
    assert not note["added"] and not note["shown"] and not note["works"]
    for name in (("ask", "service"), ("make", "service")):
        row = rows[name]
        assert row["works"] and row["saw_routes"] and row["called"] == 2
        assert not row["failed_calls"] and not row["noted"] and row["woke"] == 0
        assert not row["guide_missing"]
    made = rows["make", "service"]
    assert made["offered"] and made["checked"] and made["clean"] and made["shares_code"]
