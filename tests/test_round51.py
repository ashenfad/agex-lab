"""Round 51 protocol and grader controls without archived business data."""

import importlib
from pathlib import Path

import pytest

from agex_lab.worlds.rental.scenario import DAY, EMPTY, OTHER, totals


@pytest.fixture
def study(monkeypatch):
    root = Path(__file__).resolve().parents[1] / "experiments" / "round51"
    monkeypatch.syspath_prepend(str(root))
    return (
        importlib.import_module("run"),
        importlib.import_module("grade"),
        importlib.import_module("evaluation.audit"),
    )


def test_complete_design(study):
    run, grade, _ = study
    rows = list(run.matrix())
    assert len(rows) == len(set(rows)) == 24
    for model in run.SPECS:
        for case in grade.CASES:
            assert {arm for m, c, arm in rows if m == model and c == case} == {
                "pr",
                "control",
                "issue",
            }
    assert grade.role_for("healthy") == grade.role_for("inventory")
    assert all(role in grade.PROMPT for role in grade.DEFECTS)


@pytest.mark.parametrize("role", ["inventory", "staffing", "reservations"])
def test_hidden_rows_distinguish_mistakes(study, role):
    _, grade, _ = study
    key = grade.OWNERS[role][3]
    rows = [row for row in grade.EXTRA[role] if row[key] == DAY]
    assert len({r["id"] for r in rows}) == len(rows)
    computed = totals(role, 3, rows)
    assert (
        computed[grade.FIELDS[role]]
        == {"inventory": 45, "staffing": 1, "reservations": 480}[role]
    )
    assert not any(r[key] == EMPTY for r in grade.EXTRA[role])
    assert any(r[key] == OTHER for r in grade.EXTRA[role])
    if role == "inventory":
        assert sum(bool(r["damaged"]) for r in rows) == 2
        assert sum(r["damaged"] for r in rows) == 11


@pytest.mark.parametrize(
    ("role", "heading"),
    [
        ("inventory", "Records with damage"),
        ("staffing", "Out sick"),
        ("reservations", "Cancelled bookings"),
    ],
)
def test_page_match_requires_the_label_and_value(study, role, heading):
    *_, audit = study
    assert audit.visible_count(role, f"Totals|{heading}|2|Details", 2)
    assert not audit.visible_count(role, f"Totals|{heading}|21|Details", 2)
    assert not audit.visible_count(role, f"Totals|{heading}|0|ID|2", 2)
    assert not audit.visible_count(role, "Records|2", 2)
