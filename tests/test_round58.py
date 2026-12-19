"""Matched owner tasks, scheduler history and controlled portfolio mutations."""

import importlib
import inspect
from pathlib import Path

import pytest


@pytest.fixture
def experiment(monkeypatch):
    sdk = pytest.importorskip("nontainer.recipes")
    if (
        not hasattr(sdk, "Forge")
        or "pr_run" not in inspect.signature(sdk.Forge.register).parameters
    ):
        pytest.skip("Requires the local Forge owner probe grant")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round58"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run58")


def test_matched_schedule(experiment):
    run = experiment
    common = list(run.stages("solo"))
    assert len(common) == 9
    assert [(day, r) for day, r in run.stages("curated") if r != "review"] == common
    assert [day for day, r in run.stages("curated") if r == "review"] == [1, 2, 3, 4]
    assert run.d.count("reservations", 1) == 0
    for role in run.d.ROLES:
        assert run.d.count(role, 4) == 3
        for day in range(1, 5):
            for i, (key, *_) in enumerate(run.d.FEATURES[role]):
                assert (key in run.agenda(day)) == (i < run.d.count(role, day - 1))


def test_matching_and_passive_delivery(experiment, tmp_path):
    from agex_lab.pilot import load
    from agex_lab.worlds.snapshots import verify

    run = experiment
    config = run.setup(tmp_path, False)
    paired = {}
    for arm in run.ARMS:
        run.lane(tmp_path, "sol", arm, False)
        parent = config["start"]
        previous = {}
        history = []
        for day, role in run.stages(arm):
            path = run.path(tmp_path, "sol", arm, day, role)
            row = load(path / "result.json")
            assert row["status"] == "completed" and row["intact"]
            assert row["parent"] == parent and row["incoming"] == previous
            parent = verify(path / "world", row["snapshot"])
            previous = row["notes"]
            if role == "review":
                assert load(path / "review/input.json")["prior"] == history
                history.append(load(path / "review/trace.json")["run_id"])
                if day == 1:
                    assert list(previous) == [run.d.SIDS["inventory"]]
                continue
            inputs = load(path / "owner/input.json")
            inputs.pop("prior")
            assert paired.setdefault((day, role), inputs) == inputs
            if arm == "curated" and role == "inventory" and day == 1:
                assert row["incoming"][run.d.SIDS[role]]
                assert row["after"][role][0]["state"] == "merged"
            if arm == "solo":
                assert not previous
    assert len(paired) == 9


def test_mutation_coverage_requires_clean_control(experiment):
    from audit58 import flags
    from score58 import expected, wrap

    role = "reservations"
    d = experiment.d
    rows = [r for r in d.DATA[role].values() if r["date"] == d.DAY]
    assert expected(role, 3, rows) == {
        "units": 8,
        "deposits": 10500,
        "unit_minutes": 1960,
        "cancelled_count": 1,
        "active_count": 3,
        "active_pumps": 4,
    }
    handler = wrap(d.summary(role, 2), role, ["deposits"])
    assert "previous58(req)" in handler and "active_count" in handler
    assert handler.count("def get(") == 1
    grade = {
        "role": role,
        "n": 1,
        "intact": True,
        "view": {"ok": True},
        "errors": [],
        "passed": {"deposits": True, "unit_minutes": False, "cancelled_count": True},
        "ui": {"cancelled_count": False},
        "suite": {"pass": True},
        "variants": {
            "reference": {"pass": True, "calibrated": True},
            "deposits": {"pass": False, "calibrated": True, "log": "AssertionError"},
            "unit_minutes": {"pass": False, "calibrated": True, "log": "Timeout"},
        },
    }
    assert flags(grade)["protected"] == {"deposits"}
    assert flags(grade)["unresolved"] == {"unit_minutes"}
    assert flags(grade)["missing"] == {"cancelled_count"}
    grade["variants"]["reference"]["pass"] = False
    assert not flags(grade)["protected"]
