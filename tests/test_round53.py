"""Round 53 controls and evidence rules without model calls or run archives."""

import importlib
from pathlib import Path

import pytest

from agex_lab.runner import save


@pytest.fixture
def audit(monkeypatch):
    if not hasattr(pytest.importorskip("nontainer"), "EnvironmentRunner"):
        pytest.skip("Needs the local disposable review runner")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round53"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("audit53")


def test_crossed_design(audit):
    rows = set(audit.matrix())
    assert len(rows) == 32
    assert rows == {
        (model, case, arm)
        for model in ("sol", "deepseek")
        for case in ("clean", "identity", "conflict", "total")
        for arm in ("control", "sweep", "issue", "pr")
    }


def test_review_action_needs_receipt(audit, tmp_path):
    cmd = "ws-env run --from cedar-wren ws-pytest -q"
    report = "ws-gh issue create -R cedar-wren -t Broken"

    def check(line, result):
        parts = [
            {"kind": "tool_call", "call_id": "one", "args": {"command": line}},
            {"kind": "tool_result", "call_id": "one", "content": result},
            {"kind": "tool_call", "call_id": "two", "args": {"command": report}},
        ]
        save(tmp_path / "trace.json", {"messages": [{"parts": parts}]})
        return audit.actions(tmp_path)

    assert check(cmd, "1 passed in 0.5s")["prior_suite"]
    assert not check(cmd + "; " + report, "1 failed")["prior_suite"]
    assert not check(cmd, "Project unavailable")["ran_suite"]
    assert not check("ws-gh pr checks 2", "Check failed")["checks"]
    assert check("ws-gh pr checks 2", "Checks passed on cedar-wren")["checks"]


def test_regression_needs_positive_control(audit):
    def detects(baseline, fault):
        return audit.detects(
            {
                "regression": {
                    "clean": {"pass": baseline},
                    "identity": {"pass": False, "output": fault},
                }
            },
            "identity",
        )

    assert detects(True, "AssertionError")
    assert not detects(False, "AssertionError")
    assert not detects(True, "ImportError")


def test_fixtures_only_change_intended_handler(audit):
    from fixture import files

    clean = files("clean")
    for case in ("identity", "conflict", "total"):
        altered = files(case)
        assert {k for k in clean if clean[k] != altered[k]} == {
            "app/api/summary.py" if case == "total" else "app/api/lessons.py"
        }
