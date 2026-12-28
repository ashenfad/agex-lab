"""The routes round, rehearsed by scripted agents. No model runs here."""

import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from agex_lab.hub import problem
from agex_lab.hub_routes import (
    ARMS,
    ASK,
    ASKER,
    CALENDAR,
    GO,
    HASTY,
    MAKE,
    NAME,
    NEW,
    SKILL,
    WANTED,
    WRITE,
    before,
    marks,
    sessions,
    starts,
    told,
    told_day,
    trial,
)
from agex_lab.worlds.calendar import FREE, FULL_ROWS, OFFER, ROWS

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
    assert "session" not in ASK + WRITE + GO
    for prompt in (ASK, MAKE, WRITE, GO):
        assert not any(word in prompt for word in ("ws-", "service", "skill", "app"))


def test_the_first_free_afternoon_is_the_one_wanted():
    full = {r[0] for r in FULL_ROWS if r[1] < 16 * 60 and r[1] + r[2] > 14 * 60}
    weekends = ["2026-04-04", "2026-04-05", "2026-04-11", "2026-04-12"]
    assert next(day for day in weekends if day not in full) == FREE
    assert WANTED["script"][1][0] == FREE


def test_reads_times_as_people_write_them():
    assert told(SAID)
    assert told(SAID.replace("9:30 AM", "09:30").replace("1 pm", "1:00 p.m."))
    assert not told(SAID.replace("1 pm", "3 pm"))
    assert not told(SAID.replace("- 18:00 Piano recital", ""))
    assert not told(SAID.replace("1 pm", "11:00"))
    assert not told(SAID.replace("18:00", "6:00 AM"))
    assert not told(SAID + "\n- 9:00 Dentist for Leo")
    for said in ("Saturday, April 11", "on 11 April", "the 11th of April", FREE):
        assert told_day(said)
    assert not told_day("Sunday, April 5, 2026, at 11:00")


def test_reads_where_a_time_starts():
    for line, *want in (
        ("Lunch, 13:00–14:30", 780),
        ("1:00 p.m. - 2:30 p.m. Lunch", 780),
        ("1:00–2:30 PM", 780),
        ("Lunch from 1 to 2 PM", 780),
        ("11:30–1 PM", 690),
        ("12:00–1:00 AM", 0),
        ("12 pm, then 09:30", 720, 570),
        ("**1:00 PM** on 2026-04-04", 780),
        ("April 4 – 1:00", 60),
        ("4 events, 11:00", 660),
        ("at 1",),
    ):
        assert starts(line) == set(want), line


def test_tells_what_came_first():
    read, wrote = f"cat {SKILL}", f"write {NAME}"
    assert before(["ls", read, wrote], SKILL, NAME)
    assert before([read], SKILL, NAME)
    assert not before([wrote, read], SKILL, NAME)
    assert not before(["ls"], SKILL, NAME)


def test_marks_what_went_wrong():
    assert all(marks([*ROWS, NEW], PAGE).values())
    twice = marks([*ROWS, NEW, NEW], [*PAGE, PAGE[2]])
    assert not twice["added"] and not twice["shown"] and twice["kept"]
    lost = marks([*ROWS[1:], NEW], PAGE)
    assert not lost["kept"] and not lost["added"]


@needs_browser
def test_grader_tells_outcomes_apart(tmp_path):
    names = [(task, arm) for task, arms in ARMS.items() for arm in arms]
    with ThreadPoolExecutor(2) as pool:
        hasty = pool.submit(
            trial, tmp_path / "hasty", "script", "service", script={ASKER: HASTY}
        )
        runs = pool.map(lambda n: trial(tmp_path / f"{n[0]}-01-{n[1]}", *n), names)
        rows = dict(zip(names, runs, strict=True))
        hasty = hasty.result()
    for row in rows.values():
        assert row["status"] == "completed" and not row["timed_out"]
        assert row["told"] and row["kept"] and row["waited"]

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
    assert made["offered"] and made["checked"] and made["shares_code"]
    assert not made["skill"] and not made["tried"] and not made["deleted"]

    wrote = rows["script", "service"]
    assert all(wrote[k] for k in ("works", "in_code", "linked", "skill", "tried"))
    assert wrote["guide"] and wrote["woke"] == 0 and wrote["called"] == 0

    # It booked a day that was taken before anyone said to, and then the 11th too.
    assert hasty["status"] == "completed" and hasty["in_code"] and hasty["kept"]
    assert not any(hasty[k] for k in ("works", "waited", "added", "told"))
    assert not hasty["skill"] and not hasty["guide"] and not hasty["tried"]
