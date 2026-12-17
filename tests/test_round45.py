"""Offline checks for the independently grown business and its branch points."""

from copy import deepcopy

import pytest

from agex_lab.native_workplace import command, http
from agex_lab.pilot import load
from agex_lab.round45 import run
from agex_lab.round45_review import audit, branch
from agex_lab.worlds.rental.grading import check, page_text
from agex_lab.worlds.rental.scenario import DAY, EVENTS, OWNERS, totals, wanted
from agex_lab.worlds.snapshots import restore, seal, verify


def test_sealed_store_detects_mutations(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    (root / "file").write_bytes(b"original")
    key = seal(root, {"date": DAY})
    assert restore(root, tmp_path / "copy", key) == {"date": DAY}
    (tmp_path / "copy/file").write_bytes(b"separate")
    verify(root, key)
    with pytest.raises(ValueError):
        restore(root, root / "child", key)
    (root / "file").write_bytes(b"tampered")
    with pytest.raises(ValueError):
        restore(root, tmp_path / "another", key)


def test_browser_decodes_quoted_text_before_matching_ids():
    text = "Row ID\nAda\tNorth"
    assert page_text(repr(text)) == text
    assert page_text(text) == text
    assert page_text(None) is None


def test_final_rules_and_prompts():
    assert len(EVENTS) == 7
    for e in EVENTS:
        assert not any(
            word in e.prompt().lower()
            for word in ["dashboard", "commons", "share", "integration"]
        )
    expected = {
        "staffing": {"paid": 1470, "certified": 1140, "overtime": 90},
        "inventory": {"physical": 11, "held": 3, "usable": 7},
        "reservations": {"units": 8, "deposits": 10500, "unit_minutes": 1960},
    }
    for role, rows in wanted(len(EVENTS)).items():
        key = OWNERS[role][3]
        todays = [r for r in rows.values() if r[key] == DAY]
        assert totals(role, 3, todays) == expected[role]


def test_grading_supports_extra_metrics_but_requires_all_requested_keys(monkeypatch):
    extras = {"paid": 0, "sick": 0}

    def response(app, path):
        return {"status": 200, "body": extras if "totals" in path else []}

    monkeypatch.setattr("agex_lab.worlds.rental.grading.http", response)

    def passes():
        return check(None, "staffing", 1, {})[DAY]["totals"]

    assert passes()
    extras["paid"] = False
    assert not passes()
    del extras["paid"]
    assert not passes()


@pytest.fixture(scope="module")
def business(tmp_path_factory):
    base = tmp_path_factory.mktemp("world")
    run(base)
    assert not (base / "ledger.json").exists()
    return base


def test_replay_and_resume(business):
    rows = audit(business)
    assert sum(r["checks"] for r in rows) == 90
    assert [r["prior_turns"] for r in rows] == [0, 1, 0, 1, 0, 2, 1]
    last = business / "scripted/07/result.json"
    info = load(last)
    run(business)
    assert load(last) == info
    assert not (last.parent / "attempt-2").exists()


def test_mutating_a_branch_cannot_change_its_sibling_or_origin(business):
    end = business / "scripted/07"
    sid = OWNERS["staffing"][0]
    with branch(end) as a, branch(end) as b:
        before = deepcopy(b.state["databases"])
        with a.session(sid) as (ws, app, *_):
            ws.files.write("decision.txt", "one branch")
            row = dict(before[sid]["Ada"], sick=True)
            command(ws, "ws-env reset test --copy-live")
            assert http(app, "/api/shifts", row, test=True)["status"] == 200
            assert a.state["databases"] == before
            assert http(app, "/api/shifts", row)["status"] == 200
        assert a.state["databases"][sid]["Ada"] == row
        for s in before.keys() - {sid}:
            assert a.state["databases"][s] == before[s]
        with b.session(sid) as (ws, *_):
            assert not ws.files.exists("decision.txt")
        assert b.state["databases"] == before
    with branch(end) as reopened:
        assert reopened.state["databases"] == before
        assert len(reopened.state["directory"]) == 5
        assert reopened.state["date"] == "2027-03-27"
    with branch(business / "scripted/02") as earlier:
        assert OWNERS["inventory"][0] not in earlier.state["directory"]
        assert len(earlier.state["history"][sid]) == 2
