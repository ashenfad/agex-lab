from pathlib import Path

import pytest

from agex_lab import primer_trial, runtime_report, runtime_trial


def test_preserve_all_prior_tasks_except_guidance():
    pytest.importorskip("nontainer.commons")
    for job in primer_trial.jobs():
        old, request = primer_trial.prepare(job)
        new, record = runtime_trial.prepare(job)
        assert record == request | {
            "primer": request["primer"] + "\n" + runtime_trial.TEACHING
        }
        assert new == old | {"primer": record["primer"]}


def test_ws_pytest_is_available_and_can_import_vendored_code():
    pytest.importorskip("nontainer.commons")
    with runtime_trial.testing_workspace(primer_trial.peers("game"), {}) as (ws, _, _):
        assert ws.terminal("ws-lib install mazekit")
        ws.files.write(
            "tests/test_maze.py",
            """from vendor.mazekit import distance
def test_timing():
    assert distance({"grid":["S0E"], "cap":4}) == 4
""",
        )
        result = ws.terminal("ws-pytest -q")
        assert result and "1 passed" in result.stdout


def test_process_scoped_patches_revert_after_failure(monkeypatch):
    def interrupt(*args, **kwargs):
        assert runtime_trial.connected.workspace is runtime_trial.testing_workspace
        assert primer_trial.prepare is runtime_trial.prepare
        raise RuntimeError("offline check")

    monkeypatch.setattr(primer_trial, "execute", interrupt)
    with pytest.raises(RuntimeError, match="offline check"):
        runtime_trial.execute(("haiku", "game", "info"), base=Path("unused"))
    assert runtime_trial.connected.workspace is runtime_trial.original_workspace
    assert primer_trial.prepare is runtime_trial.original_prepare


def test_friction_counts_each_category_only_once_and_ignores_prompt():
    message = "ImportError: Import of 'copy' is not allowed (line 1)"
    parts = [
        {"kind": "text", "text": "ImportError: Import of 'argparse' is not allowed"}
    ]
    for i, text in enumerate(
        (message + " error during collection", message, "=== 4 passed in 0.2s ===")
    ):
        parts.append(
            {
                "kind": "tool_call",
                "name": "terminal",
                "call_id": str(i),
                "args": {"command": "ws-pytest"},
            }
        )
        parts.append(
            {
                "kind": "tool_result",
                "name": "terminal",
                "call_id": str(i),
                "content": text,
            }
        )
    row = runtime_report.friction({"messages": [{"parts": parts}]})
    assert row["features"] == ["copy"]
    assert row["pytest"] and row["collection"] and row["test_pass"] and row["blocked"]
