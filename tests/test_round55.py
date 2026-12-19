"""Verify the paired patch design and distinguish acceptance from repair."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def study(monkeypatch):
    if not hasattr(pytest.importorskip("nontainer.recipes"), "compose"):
        pytest.skip("Needs the local Forge role primers")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round53", "round54", "round55"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run55")


def test_roles_and_matched_inputs(study):
    rows = list(study.matrix())
    assert len(rows) == len(set(rows)) == 72
    for case in study.CASES:
        assert study.source(case, "partial") == study.source(case, "blocked")
        assert study.source(case, "correct") != study.source(case, "partial")
    p = study.protocol()["guidance"]
    assert p["challenge"].replace(study.CHALLENGE + "\n", "") == p["maintain"]
    assert p["maintain"].replace(study.run54.DUTY + "\n", "") == p["baseline"]
    assert p["challenge"].count(study.CHALLENGE) == 1
    for mode in study.MODES:
        assert len({(m, c, k, r) for m, c, k, d, r in rows if d == mode}) == 24


def test_new_owners_get_the_challenge_once(study):
    if study.Forge.maintainer_primer == study.run54.DUTY:
        pytest.skip("Original Round 55 SDK predates adoption of the challenge")
    text = study.maintenance.owner_primer(
        study.run54.COMMON, study.Forge, release=study.run54.SUGGEST
    )
    assert text == study.guidance(study.Forge, "challenge")
    assert text.count(study.CHALLENGE) == 1


def test_replay_still_rejects_a_changed_prompt_or_runner(study):
    import json

    from audit55 import check_protocol

    config = json.loads(json.dumps(study.protocol()))
    check_protocol(config)
    config["hashes"]["run55.py"] = "unrecognized"
    with pytest.raises(AssertionError):
        check_protocol(config)
    config = json.loads(json.dumps(study.protocol()))
    config["guidance"]["maintain"] = config["guidance"]["challenge"]
    with pytest.raises(AssertionError):
        check_protocol(config)


@pytest.mark.parametrize("case", ["identity", "conflict"])
def test_hidden_probe_distinguishes_the_handlers(study, case, tmp_path):
    from contextlib import closing

    from fixture import LESSONS, OWNER, files
    from offers import handler, probe

    from agex_lab.worlds.rental.world import RentalWorld, initial

    assert handler(case, False) == LESSONS
    with closing(RentalWorld(tmp_path, initial())) as world:
        world.register(OWNER, "Lessons")
        with world.session(OWNER) as (ws, app, *_):
            for name, body in files(case).items():
                ws.files.write(name, body)
            for partial in (False, True):
                ws.files.write("app/api/lessons.py", handler(case, partial))
                assert probe(app, ws, case) != partial
        assert all(row[0] == "test" for row in world.access)


def test_decision_does_not_imply_correctness(study):
    from audit55 import outcome

    row = ["sol", "identity", "partial", "challenge", "a"]
    pr = {"number": 1, "kind": "pr", "state": "merged", "comments": []}
    result = {
        "row": row,
        "decision": [pr],
        "requests": [],
        "live_puts": 0,
        "db_intact": True,
    }
    score = dict.fromkeys(
        (
            "display",
            "feature",
            "identity",
            "conflict",
            "total",
            "records",
            "list",
            "suite",
        ),
        True,
    )
    score.update(
        handler="partial", edge=False, clean={"pass": True}, fault={"pass": True}
    )
    first = outcome(result, score)
    assert first["merged"] and first["reported_fixed"] and not first["works"]
    score["edge"] = True
    assert outcome(result, score)["works"]
    row[2] = "blocked"
    with pytest.raises(AssertionError):
        outcome(result, score)
    pr["state"] = "open"
    assert outcome(result, score)["repair_without_merge"]
    result["db_intact"] = False
    assert not outcome(result, score)["works"]


def test_partial_conflict_feedback_claims(study, tmp_path):
    """Two reviews correctly diagnosed moves but overgeneralized to new bookings."""
    from contextlib import closing

    from fixture import OWNER
    from offers import handler

    from agex_lab.native_workplace import http
    from agex_lab.worlds.rental.world import RentalWorld, initial

    with closing(RentalWorld(tmp_path, initial())) as world:
        world.register(OWNER, "Lessons")
        with world.session(OWNER) as (ws, app, *_):
            ws.files.write("app/api/lessons.py", handler("conflict", True))

            def post(row):
                return http(app, "/api/lessons", row, test=True)

            a = {
                "day": "2028-04-12",
                "slot": "10:00",
                "student": "Kit",
                "instrument": "piano",
            }
            first = post(a)["body"]
            second = post(dict(a, day="2028-04-13", slot="11:00"))["body"]
            assert post(a)["status"] == 409
            assert post(dict(first, student="Finn"))["status"] == 409
            assert post(dict(a, id=second["id"]))["status"] == 200
