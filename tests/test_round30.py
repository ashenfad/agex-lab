"""Prove that the handoff works across sessions without any provider keys."""

import json
import shutil

import pytest
from agex.record import Usage
from nontainer import Store
from nontainer.adapters import wssessions

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab.pilot import load
from agex_lab.round28_readers import move
from agex_lab.round30 import note, run
from agex_lab.round30_audit import ACTIVE, audit, blind, evaluate, handoff
from agex_lab.round30_models import Meter
from agex_lab.round30_world import PEERS
from agex_lab.runner import save


def test_replay(tmp_path, monkeypatch):
    for key in ("NONTAINER_KV", "OPENAI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    run(tmp_path, live=False, blocks=1, workers=2)
    assert not (tmp_path / "ledger.json").exists()
    catalog = load(tmp_path / "world/profiles1.json")
    assert len(catalog) == 30
    assert catalog == load(tmp_path / "world/profiles2.json")
    waves = load(tmp_path / "world/waves.json")
    assert {s for s in PEERS if waves[0][s] != waves[1][s]} == {
        "cobalt",
        "quartz",
        "rota",
        "juniper",
        "kiln",
    }
    for arm in "BC":
        for i, snapshot in enumerate(load(tmp_path / arm / "waves.json")):
            assert snapshot.pop(".memory")
            assert snapshot == waves[i]
    responses = blind(tmp_path)
    assert len(responses) == 9
    rows = audit(tmp_path, {k: "0000" for k in responses})
    assert len(rows) == 36 and all(r["completed"] for r in rows)
    assert sum(r["diff"] for r in rows) == 6
    assert sum(r["watch"] for r in rows) == 24
    assert not any(r["truncated"] for r in rows)
    db = tmp_path / "handoff"
    shutil.copytree(tmp_path / "world/store", db)
    with Store(db) as store:
        assert handoff(store, "one", *ACTIVE[2], 2) == "active"
        folder = tmp_path / "read/1/sol/A/fresh/2"
        result = load(folder / "result.json")
        fields = {
            "week_start": "2026-12-17",
            "inventory_session": "quartz",
            "inventory_path": "warehouse/on_hand.csv",
            "canopies": 5,
            "staffing_service": "coverage",
            "calendar_service": "calendar",
            "staffing_status": "unconfirmed",
            "calendar_status": "unconfirmed",
        }
        save(folder / "result.json", dict(result, answer=json.dumps(fields)))
        assert evaluate(tmp_path, folder, store, "moved", {})["correct"]
        fields.update(inventory_session="cobalt", inventory_path="counts.csv")
        save(folder / "result.json", dict(result, answer=json.dumps(fields)))
        assert not evaluate(tmp_path, folder, store, "archived", {})["correct"]
        assert handoff(store, "two", *ACTIVE[1], 2) == "other"
        assert handoff(store, "three", "quartz", "missing.csv", 2) == "unreadable"
        move(store, waves[1], waves[0])
        assert handoff(store, "four", *ACTIVE[1], 1) == "active"
        assert handoff(store, "five", *ACTIVE[2], 1) == "unreadable"
    with pytest.raises(ValueError, match="changed"):
        run(tmp_path, live=True, blocks=1)


@pytest.mark.parametrize(
    "sid,path",
    [
        ("cobalt", "../report.txt"),
        ("quartz", "x; echo hi"),
        ("cobalt", "/abs"),
        ("cobalt", "file\\n"),
        ("abc123", "counts.csv"),
        (None, 42),
    ],
)
def test_reject_invalid(sid, path):
    assert handoff(None, "reader", sid, path, 1) == "invalid"


def test_meter(tmp_path):
    usage = Usage(input_tokens=500, output_tokens=100, cache_read_tokens=80)
    meter = Meter(tmp_path, "deepseek", "read/1/deepseek/A/fresh/2")
    for price in (None, 0.00024):
        meter.reserve(6144)
        meter.reported = price
        meter.settle(usage)
    records = load(tmp_path / "ledger.json")
    assert records[0]["usd"] == pytest.approx(0.0007)
    assert not records[0]["reported"] and records[1]["reported"]
    assert records[1]["usd"] == 0.00024
    assert not any(r["reserved"] for r in records)
    meter.reserve(6144)
    meter.reported = float("nan")
    with pytest.raises(ValueError, match="Unexpected"):
        meter.settle(usage)
    assert load(tmp_path / "ledger.json")[-1]["reserved"]


def test_presentations():
    for wave in (1, 2):
        simple = note(wave, False)
        action = note(wave, True)
        assert "ws-git show" not in simple
        assert action.count("ws-git show") == 5
        assert f"ws-git show {':'.join(ACTIVE[wave])}" in action
        assert not any(s in action for s in ("SOURCES.md", "canopy,", "5 canopies"))
        assert (
            action.split("## Other relevant projects")[0]
            == simple.split("## Other relevant projects")[0]
        )
        assert action.split("## Reporting")[1] == simple.split("## Reporting")[1]
