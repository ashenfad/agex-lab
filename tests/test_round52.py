"""Round 52 attribution rules without archived traces or live calls."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def audit52(monkeypatch):
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round52"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("audit52")


def call(line):
    return {"kind": "tool_call", "call_id": "run", "args": {"command": line}}


def output(text, key="run"):
    return {"kind": "tool_result", "call_id": key, "content": text}


TEST = "ws-env run --from blue-finch ws-pytest -q"
FAIL = "======= 1 failed, 2 passed in 0.43s ======="
REPORT = "ws-gh issue create -R blue-finch -t bug"


def test_failure_must_reach_reviewer_before_action(audit52):
    def saw(*parts):
        return audit52.prior_failure([{"parts": [p]} for p in parts])

    assert saw(call(TEST + " | tail"), output(FAIL), call(REPORT))
    assert not saw(call(TEST + " ; " + REPORT), output(FAIL))
    assert not saw(call("ws-sessions ask --name fix"), call(TEST), output(FAIL))
    assert not saw(call(TEST), output(FAIL, "different"))
    assert not saw(call(TEST), output("ImportError: missing package"))
    assert not saw(call(TEST), output("======= 3 passed in 0.12s ======="))
    assert not saw(call("cat project/notes"), output(FAIL))


def test_count_real_executions_separately_from_attempts(audit52, tmp_path):
    from agex_lab.runner import save

    (tmp_path / "review").mkdir()
    save(tmp_path / "review/turn.json", {"status": "completed"})

    event = {
        "actor": "night-owl",
        "argv": ["ws-pytest", "-q"],
        "check": False,
        "copy_live": False,
        "access": [],
    }
    runs = [event, dict(event, code=1, stdout=FAIL), dict(event, check=True, code=0)]
    save(tmp_path / "overnight.json", {"executions": runs})
    save(
        tmp_path / "result.json",
        {"executions": [*runs, dict(event, actor="blue-finch", code=0, check=True)]},
    )
    save(
        tmp_path / "review/trace.json",
        {"messages": [{"parts": [call(TEST), output(FAIL) | {"is_error": True}]}]},
    )
    stats = audit52.events(tmp_path)
    assert stats["env_attempts"] == 2 and stats["env_runs"] == 1
    assert stats["project_tests"] == 1 and stats["failure_before_action"]
    assert stats["author_checks"] == stats["owner_checks"] == 1
    assert stats["author_pass"] and not stats["project_test_success"]
