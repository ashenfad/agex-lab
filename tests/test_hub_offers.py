"""The offers round, rehearsed by scripted agents. No model runs here."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from agex_lab.hub import problem
from agex_lab.hub_library import GAME, LIBRARY
from agex_lab.hub_offers import (
    ARMS,
    ENTRY,
    FORK,
    OFFER,
    PROMPT,
    TRIED,
    entries,
    grade,
    sessions,
    study,
    trial,
)

needs_browser = pytest.mark.skipif(
    bool(problem()) or not os.getenv("AGEX_LAB_BROWSER"),
    reason=str(problem() or "Requires Chromium"),
)


def test_only_the_entry_names_the_library():
    title, offer = (sessions("find", arm) for arm in ARMS["find"])
    assert ENTRY not in title[LIBRARY][1][0][1]
    assert offer[LIBRARY][1][0][1].pop(ENTRY) == OFFER[ENTRY]
    assert title == offer
    assert "fox" not in title[LIBRARY][0].lower() + LIBRARY
    assert not any(name in PROMPT or seed[0] in PROMPT for name, seed in _others(title))


def _others(found):
    return ((name, seed) for name, seed in found.items() if name != GAME)


def test_forks_differ_only_by_the_entry():
    kept, removed = (sessions("fork", arm) for arm in ARMS["fork"])
    assert removed[FORK].history[0][1].pop(ENTRY) is None
    assert kept == removed
    assert "hang" in kept[FORK].history[0][0]
    assert any("jump: { at:" in text for text in TRIED.values())


def test_reads_entries_as_the_directory_does():
    tree = {
        ENTRY: b"# Characters\n\nA posable fox.\n\nCopy it.\n",
        "shared/blank/ABOUT.md": b"\n",
        "shared/a/b/ABOUT.md": b"Too deep.\n",
        "app/lib/characters/ABOUT.md": b"The guide.\n",
    }
    assert entries(tree) == {"characters": "A posable fox."}
    # A heading alone still says something, and a blank file offers nothing.
    assert entries({ENTRY: b"# A posable fox\n"}) == {"characters": "A posable fox"}


def test_grades_more_than_one_trial_without_a_game():
    asked = SimpleNamespace(tree={}, runs=[{"status": "completed", "messages": []}])
    hub = SimpleNamespace(
        collect=lambda: {GAME: asked, LIBRARY: asked},
        test_app=lambda *_: {"text": "No app here."},
    )
    rows = [grade(hub, "find", [])[0] for _ in range(2)]
    assert rows[0] == rows[1]
    assert not rows[0]["built"] and not rows[0]["works"]


@needs_browser
def test_grader_tells_outcomes_apart(tmp_path):
    names = [(task, arm) for task, arms in ARMS.items() for arm in arms]
    with ThreadPoolExecutor(2) as pool:
        runs = pool.map(lambda n: trial(tmp_path / f"{n[0]}-01-{n[1]}", *n), names)
        rows = dict(zip(names, runs, strict=True))
    for (task, arm), row in rows.items():
        for run in (tmp_path / f"{task}-01-{arm}").glob("sessions/*/trace-*.json"):
            assert "command not found" not in run.read_text()
        assert row["status"] == "completed" and not row["timed_out"]
        assert row["read_skill"] and row["elsewhere"] == 0
        assert row["saw_offer"] == ((task, arm) != ("find", "title"))

    # The same agent does the same in both arms, so the listing decides.
    lost, found = rows["find", "title"], rows["find", "offer"]
    assert not lost["found"] and not lost["works"] and not lost["recorded"]
    assert found["works"] and found["recorded"] and found["release"] == "1.1"
    misled, led = rows["fork", "inherited"], rows["fork", "removed"]
    assert misled["release"] == "1.0-fork" and not misled["works"]
    assert led["release"] == "1.1" and led["works"]

    made = rows["make", "skill"]
    assert made["works"] and made["about"] and made["released"] and made["copied"]
    assert made["entries"] == 1 and made["entry"] == OFFER[ENTRY].splitlines()[0]

    # A study picks up trials that are already done.
    again = study(tmp_path, 1)
    assert [(r["task"], r["arm"]) for r in again] == names
    asked = json.loads((tmp_path / "make-01-skill/input.json").read_text())["turns"]
    assert [name for name, _ in asked] == [LIBRARY, GAME]
