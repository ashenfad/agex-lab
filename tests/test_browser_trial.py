"""Synthetic checks for the offline grader. No models or browser needed."""

import pytest

pytest.importorskip("nontainer.apps.libraries")

from agex_lab.browser_grade import adopted_fix, check
from agex_lab.browser_trial import TECH, app_config, check_resume, setup
from agex_lab.runner import save
from agex_lab.workplace_services import Lab


def test_shift_rows_filter_and_accessibility():
    north = {
        "rows": [["A", "A North 08:00–13:00", None], ["C", "C North 12:00–17:00", None]]
    }
    assert check(north, "analytics", False, "North")
    assert not check(north, "analytics", True, "North")
    assert not check(north, "analytics", False, "South")
    assert not check(north, "analytics", False, None)
    north["rows"].pop(0)
    assert check(north, "analytics", True, "North")
    north["rows"][0][1] = "C North 12:00–18:00"
    assert not check(north, "analytics", True, "North")


def test_dashboard_replay_checks_both_live_sources_and_upgrade():
    rows = [
        ["B", "B North 09:30–16:00", "Shift B"],
        ["C", "C North 12:00–17:00", "Shift C"],
        ["D", "D South 09:00–15:00", "Shift D"],
        ["E", "E South 10:00–16:00", "Shift E"],
    ]
    observation = {"rows": rows, "pickups": "6"}
    assert check(observation, "upgrade", True, None)
    assert not check(observation, "upgrade", False, None)
    rows[0][2] = ""
    assert not check(observation, "upgrade", True, None)
    assert check(observation, "dashboard", True, None)
    observation["pickups"] = "5"
    assert not check(observation, "dashboard", True, None)


def test_agent_can_see_both_conventions(tmp_path):
    app = app_config(tmp_path)
    with setup(app), Lab() as lab, lab.session("staffing") as (ws, rt, _, _):
        assert rt.config is app
        guide = ws.files.read("skills/building-apps/SKILL.md")
        assert b"ws-lib build" in guide and b"_libs/imports.js" in guide
        assert set(TECH) == {"esm", "tsx"}


def test_repair_requires_changed_vendor_bytes_and_unchanged_app():
    from agex_lab.workplace import ROLES

    pins = {"alias": {"source": f"{ROLES['staffing']}:shared/grid"}}
    entry = "vendor/alias/dist/index.js"
    owner = {"shared/grid/dist/index.js": b"fixed"}
    before = {"app/index.html": b"same", entry: b"old"}
    after = before | {entry: b"fixed"}
    assert adopted_fix(before, after, owner, pins)
    assert not adopted_fix(after, after, owner, pins)
    assert not adopted_fix(before, after, {}, pins)
    assert not adopted_fix(before, after | {"app/app.js": b"edit"}, owner, pins)


def test_browser_resume_protects_unfinished_and_reserved_turns(tmp_path):
    label = "luna/esm/author"
    turn = tmp_path / label
    turn.mkdir(parents=True)
    ledger = tmp_path / "ledger.json"
    check_resume(tmp_path)
    save(ledger, [{"label": label, "reserved": False}])
    with pytest.raises(ValueError, match="interrupted"):
        check_resume(tmp_path)
    save(turn / "result.json", {"requests": 1})
    check_resume(tmp_path)
    save(ledger, [{"label": label, "reserved": True}])
    with pytest.raises(ValueError, match="interrupted"):
        check_resume(tmp_path)
