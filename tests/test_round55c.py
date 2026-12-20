"""Keep both friction arms matched and count actual host-side dispatches."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def study(monkeypatch):
    if not hasattr(
        pytest.importorskip("nontainer.virtual_process"), "check_dependencies"
    ):
        pytest.skip("Round 55C needs the archived subprocess_commands spike")
    if not hasattr(pytest.importorskip("termish"), "run_argv"):
        pytest.skip("Needs the local Termish argv branch")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round53", "round55b", "round55c"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run55c")


def test_dispatch_counts(study):
    from audit55c import commands

    observations = [
        {"command": "ws-env", "status": 0},
        {"command": "ws-curl", "status": 0},
        {"command": "ws-curl", "status": 22},
        {"command": "ws-env", "status": None},
    ]
    assert commands(observations, "after") == {
        "dispatches": 4,
        "reset_ok": 1,
        "curl_ok": 1,
        "dispatch_errors": 2,
    }
    with pytest.raises(AssertionError):
        commands(observations, "before")


def test_preview_pair(study, tmp_path, monkeypatch):
    from audit55c import audit

    from agex_lab.pilot import load
    from agex_lab.runner import save

    key = study.fixture.prepare(tmp_path / "start", "clean")
    pair = [r for r in study.study.matrix() if r[:3] == ("sol", "reset", "a")]
    assert len(pair) == 2
    monkeypatch.setattr(study.study, "matrix", lambda: iter(pair))
    save(tmp_path / "protocol.json", study.protocol(False, key))
    for row in pair:
        study.trial(tmp_path, row, False)
    rows = {r["arm"]: r for r in audit(tmp_path)}
    assert rows["before"]["dispatches"] == 0
    assert rows["after"]["dispatches"] == 3
    assert all(r["preview_ok"] and r["live_puts"] == 0 for r in rows.values())
    path = tmp_path.joinpath(*pair[0], "owner", "input.json")
    data = load(path)
    data["system"] += " drift"
    save(path, data)
    with pytest.raises(AssertionError):
        audit(tmp_path)
