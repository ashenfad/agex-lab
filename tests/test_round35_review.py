"""Secondary diagnostics are independent of answer grading."""

import pytest

from agex_lab.round35_review import paired, timing
from agex_lab.round35_world import RULE, world
from agex_lab.runner import save


def test_compare_only_matched_pairs():
    rows = [
        {
            "model": "sol",
            "study": "A",
            "block": 1,
            "task": task,
            "arm": arm,
            "calls": value,
        }
        for arm, values in {"directory": [1, 2, 4], "example": [2, 2, 1]}.items()
        for task, value in enumerate(values)
    ]
    assert paired(rows, "calls", "directory", "example") == (1, 1, 1)
    with pytest.raises(ValueError, match="Repeated"):
        paired(rows + rows, "calls", "directory", "example")


def test_evidence_timing_ignores_claims(tmp_path):
    files, cases = world("B", 1)
    evidence = "\n".join(files[path] for path in cases["port"].refs)
    row = {
        "label": "sample",
        "study": "B",
        "block": 1,
        "task": "port",
        "rule_seen": True,
        "evidence": True,
    }
    (tmp_path / "sample").mkdir()
    messages = [
        {"role": "user", "parts": [{"kind": "text", "text": RULE}]},
        {"role": "assistant", "parts": [{"kind": "text", "text": evidence}]},
        {"role": "assistant", "parts": []},
        {"role": "tool", "parts": [{"kind": "tool_result", "content": evidence}]},
    ]
    save(tmp_path / "sample/trace.json", {"messages": messages})
    times = timing(tmp_path, row)
    assert times["rule_at"] == 0
    assert times["first_file_at"] == times["last_file_at"] == 2
    assert times["skill_at"] is times["correction_at"] is None
