"""Exercise both model roles offline and keep late finishes distinct from limits."""

import pytest
from nontainer.adapters import wssessions

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab.pilot import load
from agex_lab.round30_audit import blind
from agex_lab.round31 import CALLS, CURATORS, READERS, run
from agex_lab.round31_audit import measures, report
from agex_lab.runner import save


def test_comparison(tmp_path, monkeypatch):
    for key in ("OPENAI_API_KEY", "OPENROUTER_API_KEY", "NONTAINER_KV"):
        monkeypatch.delenv(key, raising=False)
    assert set(READERS) == set(CURATORS.values()) == {"deepseek", "sol"}
    assert READERS["deepseek"] == "openrouter:deepseek/deepseek-v4.1-flash-1214"
    run(tmp_path, blocks=1, workers=2)
    assert load(tmp_path / "manifest.json")["max_steps"] == CALLS == 40
    for arm in CURATORS:
        assert load(tmp_path / arm / "outcome.json") == {"complete": 2, "quiet": True}
    with pytest.raises(ValueError, match="changed"):
        run(tmp_path, blocks=1, max_steps=14)
    run(tmp_path, blocks=1, workers=2, stage="read")
    rows, notes = report(tmp_path, {k: "0000" for k in blind(tmp_path)})
    assert len((tmp_path / "baseline.csv").read_text().splitlines()) == 33
    assert len(rows) == 32 and all(r["completed"] for r in rows)
    assert len(notes) == 4 and all(r["cursor_count"] == 30 for r in notes)
    assert sum(r["diff"] for r in rows) == 6
    assert not (tmp_path / "ledger.json").exists()
    with pytest.raises(ValueError, match="changed"):
        run(tmp_path, blocks=1, stage="read", arms="AC")


@pytest.mark.parametrize(
    ("calls", "error", "stop", "late"),
    [
        (14, None, "completed", False),
        (15, None, "completed", True),
        (40, None, "completed", True),
        (40, "the model made 40 calls without finishing the turn", "limit", False),
        (4, "ValueError: Review context limit", "context", False),
    ],
)
def test_effort(tmp_path, calls, error, stop, late):
    status = "failed" if error else "completed"
    save(tmp_path / "result.json", {"error": error, "seconds": 3.1, "status": status})
    call = {"kind": "tool_call", "args": {"command": "ws-git ls-tree quartz"}}
    save(
        tmp_path / "trace.json",
        {"status": status, "messages": [{"parts": [call, call]}]},
    )
    row = measures(tmp_path, calls, 40)
    assert row["stop"] == stop and row["late"] == late
    assert row["by14"] == (not error and calls <= 14)
    assert row["calls"] == calls and row["tool_calls"] == 2 and row["guessed_listing"]
    with pytest.raises(ValueError):
        measures(tmp_path, 41, 40)
