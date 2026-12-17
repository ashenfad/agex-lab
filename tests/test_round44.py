"""Rental world and project boundaries. No live model calls."""

from contextlib import closing

import pytest

from agex_lab.pilot import load
from agex_lab.rental import PARTICIPANTS, expected, ledger, timeline
from agex_lab.rental_workspace import TEAM, Business
from agex_lab.round44 import trajectory
from agex_lab.workplace import DAY
from agex_lab.workplace import expected as original


@pytest.mark.parametrize("changed", [False, True])
def test_opening_matches_original_business(changed):
    assert expected("dashboard", ledger(changed), DAY, 0) == original(
        "dashboard", changed
    )


def test_changes_and_boundaries():
    rows = ledger(True, True)
    before = expected("dashboard", rows, DAY, 0)
    after = expected("dashboard", rows, DAY, 15)
    assert before["issues"] == after["issues"]
    assert after["paid"] == {"North": 630, "South": 690, "West": 300}
    assert after["issues"]["p"] == ["staff", "stock"]
    assert after["issues"]["q"] == ["stock"]
    assert "a0" not in after["issues"]
    assert after["issues"]["r4"] == ["stock"]


def test_shared_project_keeps_scratch_local_and_refuses_stale_writers(tmp_path):
    with closing(Business(tmp_path, "shared")) as business:
        business.start("staffing")
        business.start("inventory")
        with business.session("staffing") as (a, _, _, _, base, _):
            a.files.write("scratch.txt", "only here")
            a.files.write("project/a.py", "x = 1")
            business.publish(a, base)
            with pytest.raises(ValueError, match="moved"):
                business.publish(a, base)
        first = business.pin(TEAM)
        with business.session("inventory") as (b, _, _, _, base, _):
            assert not b.files.exists("scratch.txt")
            assert b.files.read("project/a.py") == b"x = 1"
            b.files.write("project/a.py", "x = 2")
            business.publish(b, base)
        with business.session("staffing") as (a, *_):
            assert a.files.read("project/a.py") == b"x = 2"
            assert a.files.read("scratch.txt") == b"only here"
        with business.store.resolve(first) as old:
            assert old.files.read("/root/task/project/a.py") == b"x = 1"


@pytest.mark.parametrize("layout", ["shared", "commons"])
def test_complete_business(tmp_path, layout):
    assert trajectory(tmp_path, False, ("scripted", layout, 15))
    root = tmp_path / "scripted" / layout / "15"
    assert not (tmp_path / "ledger.json").exists()
    for step, request in enumerate(timeline(15), 1):
        folder = root / str(step)
        info = load(folder / "input.json")
        assert info["prompt"] == request.prompt
        assert len(info["prior"]) == int(step > 3)
        checks = load(folder / "checks.json")
        assert len(checks) == min(step, 3)
        for cases in checks.values():
            assert len(cases) == 4 and all(c["ok"] for c in cases.values())
    dashboard = load(root / "4/checks.json")["dashboard"]["changed"]
    assert dashboard["observed"]["body"]["paid"]["North"] == 630
    owners = {"staffing", "inventory"} if layout == "commons" else {"dashboard"}
    assert set(dashboard["reads"]) == {PARTICIPANTS[r] for r in owners}


def test_replay_detects_a_stale_report_without_requiring_a_service():
    from agex_lab.round44_review import replay

    # A plausible snapshot of the opening day must fail as records change.
    opening = original("dashboard", False)
    files = {
        "project/__init__.py": b"",
        "project/dashboard.py": f"def report(day):\n    return {opening!r}\n".encode(),
        "app/api/report.py": b"from project.dashboard import report\ndef get(req):\n    return report(req.params['day'])\n",
    }
    for layout in ("shared", "commons"):
        scores = replay(layout, {"dashboard": files}, "dashboard", 0)["dashboard"]
        assert {k for k, v in scores.items() if v["ok"]} == {"opening"}
        assert not scores["opening"]["reads"]
