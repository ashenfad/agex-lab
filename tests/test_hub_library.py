"""The shared-library round, rehearsed by scripted agents. No model runs here."""

import json
import os
import re
import tarfile
from concurrent.futures import ThreadPoolExecutor

import pytest
from nontainer.conformance.corpus import says
from test_hub import pretend, stand_in

from agex_lab.hub import Budget, problem
from agex_lab.hub_library import ARMS, GAME, LIBRARY, TASKS, sessions, study, trial
from agex_lab.worlds.characters import DRAFT, JUMPER, NEW, OLD, SKILL, WORKSHOP

needs_browser = pytest.mark.skipif(
    bool(problem()) or not os.getenv("AGEX_LAB_BROWSER"),
    reason=str(problem() or "Requires Chromium"),
)


def test_versions_differ_as_described():
    assert (
        "jump:" in OLD["models.js"]
        and "knight" not in OLD["models.js"] + OLD["ABOUT.md"]
    )
    assert "leap" not in "".join(OLD.values())
    assert "hop:" in DRAFT["models.js"] and "leap:" not in DRAFT["models.js"]
    assert DRAFT["ABOUT.md"] == NEW["ABOUT.md"]
    assert JUMPER["app/game.js"].count("'jump'") == 3
    said = "".join(WORKSHOP.values()).lower()
    assert "release" not in said and "app/lib" not in said


@pytest.mark.parametrize("task", TASKS)
def test_conditions_differ_only_by_the_skill(task):
    plain, skill = (sessions(task, arm) for arm in ARMS)
    assert plain.keys() == skill.keys()
    for name, (title, history) in skill.items():
        (message, first), *rest = history
        assert message is None and list(first.values()) == [SKILL]
        files = plain[name][1]
        assert plain[name][0] == title
        if task == "update" and name == GAME:
            # The note the skill has an agent leave with each copy.
            note = rest[0][1].pop("app/lib/SOURCES.md")
            assert LIBRARY in note and "SOURCES.md" not in str(files)
        assert rest == (files if isinstance(files, list) else [(None, files)])


@needs_browser
def test_grader_tells_outcomes_apart(tmp_path):
    # Each trial has a Hub of its own, so they can run at once.
    names = [(task, arm) for task in TASKS for arm in ARMS]
    with ThreadPoolExecutor(2) as pool:
        runs = pool.map(lambda n: trial(tmp_path / f"{n[0]}-01-{n[1]}", *n), names)
        rows = dict(zip(names, runs, strict=True))
    for (task, arm), row in rows.items():
        # The scripted agents go on whatever a command says.
        for run in (tmp_path / f"{task}-01-{arm}").glob("sessions/*/trace-*.json"):
            assert "command not found" not in run.read_text()
        assert row["works"] == row["read_skill"] == row["recorded"] == (arm == "skill")
        assert row["status"] == "completed" and not row["timed_out"]

    mounted = rows["use", "plain"]
    assert mounted["copied"] == mounted["release"] == "1.2-dev"
    assert mounted["jumps"] and not mounted["lands"]
    pinned = rows["use", "skill"]
    assert pinned["copied"] == pinned["release"] == "1.1"

    described, made = rows["make", "plain"], rows["make", "skill"]
    assert described["gallery"] and made["gallery"]
    assert not described["about"] and not described["released"]
    assert made["about"] and made["released"] and made["copied"] == "same"
    assert not described["found"]

    patched, updated = rows["update", "plain"], rows["update", "skill"]
    assert patched["copied"] == updated["copied"] == "1.1"
    assert patched["lands"] and not patched["scores"] and updated["scores"]
    noted = tmp_path / "update-01-skill/sessions/wren-05/tree.tar"
    with tarfile.open(noted) as tree:
        note = tree.extractfile("app/lib/SOURCES.md").read().decode()
    assert re.search(r"1\.1.*commit [0-9a-f]{7}", note)

    # A study picks up trials that are already done.
    again = study(tmp_path, 1)
    assert [(r["task"], r["arm"]) for r in again] == names
    assert (tmp_path / "trials.csv").read_text().count("\n") == 7
    asked = json.loads((tmp_path / "make-01-skill/input.json").read_text())["turns"]
    assert [name for name, _ in asked] == [LIBRARY, GAME]


@needs_browser
def test_a_live_study_keeps_its_costs(tmp_path):
    # A stand-in on this machine, which does nothing and reports its tokens.
    live = {"model": "compatible:stand-in"}
    usage = {"prompt_tokens": 1_000, "completion_tokens": 500, "total_tokens": 1_500}
    ledger = tmp_path / "ledger.json"
    with stand_in([({"content": "No."}, usage)] * 2) as (url, seen):
        live["provider"] = {"COMPATIBLE_BASE_URL": url}
        # A trial cut off by the limit isn't a result, and is run again.
        with pytest.raises(SystemExit, match="limit in use-01-plain"):
            study(tmp_path, 1, ["use"], **live, budget=Budget(ledger, 0.001, pretend))
        assert not seen and len(list(tmp_path.glob("cut-use-01-plain-*"))) == 1
        rows = study(tmp_path, 1, ["use"], **live, budget=Budget(ledger, 1, pretend))
    assert [row["usd"] for row in rows] == [0.0015, 0.0015]
    assert not any(row["works"] or row["copied"] for row in rows)


@needs_browser
def test_the_game_to_update_plays(tmp_path):
    # As it starts out, on release 1.0. Leaving it there isn't an update.
    idle = {GAME: [says("It already works.")]}
    row = trial(tmp_path / "idle", "update", "plain", script=idle)
    assert row["scores"] and row["release"] == row["copied"] == "1.0"
    assert not row["works"]
