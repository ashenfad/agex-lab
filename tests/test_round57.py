"""Ensure the paired owners see the same live offer and that probes precede decisions."""

import importlib
import inspect
from pathlib import Path

import pytest


@pytest.fixture
def trial(monkeypatch):
    sdk = pytest.importorskip("nontainer.recipes")
    if (
        not hasattr(sdk, "Forge")
        or "pr_run" not in inspect.signature(sdk.Forge.register).parameters
    ):
        pytest.skip("Requires the local Forge owner probe grant")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in (
        "round51",
        "round53",
        "round54",
        "round55",
        "round56a",
        "round56b",
        "round57",
    ):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run57")


def test_branches_share_one_review(trial, tmp_path):
    from audit57 import probes

    from agex_lab.pilot import load

    matrix = list(trial.matrix(True))
    assert len({r[:3] for r in matrix}) == len(matrix) == 12
    assert list(trial.matrix(True)) == matrix
    assert {r[3][0] for r in matrix} == set(trial.ARMS)
    config = trial.setup(tmp_path, False)
    row = next(r for r in config["rows"] if r[1] == "identity")
    trial.stage(tmp_path, row, "shared", 0, False)
    canonical = []
    for arm in trial.ARMS:
        trial.follow(tmp_path, row, arm, False)
        first, morning, second, final = trial.stages(tmp_path, row, arm)
        start = load(first / "result.json")
        decision = load(morning / "result.json")
        assert decision["parent"] == start["snapshot"]
        assert decision["before"] == start["items"]
        assert decision["items"][0]["state"] == "merged"
        assert len(decision["items"][0]["comments"]) == 1
        canonical.append(load(morning / "owner/input.json"))
        result = probes(load(morning / "owner/trace.json")["messages"])
        assert result["probe_before_decision"] == (arm == "probe")
        assert result["probe_clean_calls"] == int(arm == "probe")
        assert load(second / "review/input.json")["prior"] == [
            load(first / "review/trace.json")["run_id"]
        ]
        assert (
            load(final / "owner/input.json")["prior"][-1]
            == load(morning / "owner/trace.json")["run_id"]
        )
        assert load(final / "result.json")["db_intact"]
    assert canonical[0] == canonical[1]


def test_chained_probe_does_not_count_as_waiting(trial):
    from audit57 import probes

    trace = [
        {
            "parts": [
                {
                    "kind": "tool_call",
                    "name": "terminal",
                    "call_id": "a",
                    "args": {"command": "ws-gh pr run 1 -- false; ws-gh pr merge 1"},
                }
            ]
        },
        {
            "parts": [
                {
                    "kind": "tool_result",
                    "call_id": "a",
                    "content": "[exit code 1]",
                    "is_error": True,
                }
            ]
        },
    ]
    result = probes(trace)
    assert result["probe_batched"]
    assert not result["probe_before_decision"] and not result["probe_clean_calls"]
