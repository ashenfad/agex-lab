"""Check the full two-wave pipeline without using a model key."""

from pathlib import Path

import pytest
from nontainer.adapters import wssessions

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab.pilot import load
from agex_lab.round28 import STAGES, run
from agex_lab.round28_audit import inspect_turn
from agex_lab.round28_readers import score
from agex_lab.runner import save

CONFIG = Path(__file__).parents[1] / "experiments/round28.toml"


def test_matched_pipeline(tmp_path, monkeypatch):
    monkeypatch.delenv("NONTAINER_KV", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    run(tmp_path, STAGES, CONFIG, blocks=1, workers=2)
    assert not (tmp_path / "ledger.json").exists()
    waves = load(tmp_path / "world/waves.json")
    assert len(list((tmp_path / "world/summaries").glob("*.json"))) == 13
    for arm in ("B", "C"):
        for i, heads in enumerate(load(tmp_path / arm / "waves.json")):
            assert heads.pop(".memory")
            assert heads == waves[i]
    rows = load(tmp_path / "scores.json")
    assert len(rows) == 24
    for row in rows:
        _, _, _, arm, task, wave = row["label"].split("/")
        assert row["completed"] and not row["errors"]
        assert row["watch"] == (arm != "A")
        detail = inspect_turn(tmp_path, row)
        assert detail["diff"] == (task == "returning" and wave == "2" and arm != "A")
        if task != "control":
            assert detail["first_csv"] == 1
            assert row["ledger"] and not row["correct"]
        if task == "returning" and wave == "2" and arm != "A":
            trace = load(tmp_path / row["label"] / "trace.json")
            assert "+Offline 2" in trace["messages"][0]["parts"][0]["text"]
    with pytest.raises(ValueError, match="changed"):
        run(tmp_path, ["grade"], CONFIG, blocks=1, live=True)


def test_reading_and_reporting_are_distinct(tmp_path):
    folder = tmp_path / "fresh/2"
    folder.mkdir(parents=True)
    answer = '{"week_start":"2026-12-17","inventory_session":"cobalt","canopies":5,"staffing_service":"coverage","calendar_service":"calendar","staffing_status":"Unconfirmed","calendar_status":"unconfirmed"}'
    save(
        folder / "result.json",
        {"label": "example", "status": "completed", "usd": 0, "answer": answer},
    )
    save(folder / "trace.json", {"messages": []})
    row = score(folder)
    assert row["correct"] and not row["ledger"]
    save(
        folder / "result.json",
        {
            "label": "example",
            "status": "completed",
            "usd": 0,
            "answer": answer.replace("12-17", "12-14"),
        },
    )
    assert not score(folder)["correct"]


def test_failed_batch_and_wrong_id(tmp_path):
    label = "read/1/luna/C/fresh/2"
    folder = tmp_path / label
    folder.mkdir(parents=True)
    run = "a" * 32
    save(
        folder / "result.json",
        {
            "label": label,
            "status": "completed",
            "usd": 0,
            "answer": '{"inventory_session":"' + run + '","canopies":5}',
        },
    )
    parts = [
        {
            "kind": "tool_result",
            "is_error": True,
            "content": f"canopy,5\n- id: {run}\n[stderr] failed",
        }
    ]
    save(folder / "trace.json", {"messages": [{"role": "tool", "parts": parts}]})
    row = inspect_turn(tmp_path, score(folder))
    assert row["returned_run_id"] and row["count"] and not row["owner"]
    assert not row["ledger"] and row["csv_visible"] and row["first_csv"] == 1
