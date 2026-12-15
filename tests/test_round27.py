"""Replay the live round without keys, including a stale receipt and partial edit."""

import json

import pytest
from agex.providers.scripted import ScriptedProvider
from nontainer.adapters import wssessions
from nontainer.conformance.corpus import says, writes

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab import round27
from agex_lab.curator import MEMORY
from agex_lab.pilot import load
from agex_lab.round27_grade import grade
from agex_lab.round27_repeat import repeat
from agex_lab.runner import save


def test_curator_reservation_keeps_its_original_floor(tmp_path):
    meter = round27.Budget(tmp_path, "sol", "curate")
    meter.reserve(round27.MAX_OUTPUT)
    assert load(meter.path)[0]["usd"] == round27.RESERVE == 0.48


def test_two_waves(tmp_path, monkeypatch):
    monkeypatch.delenv("NONTAINER_KV", raising=False)
    round27.run(tmp_path, False)
    waves = load(tmp_path / "waves.json")
    assert {k for k in waves[0] if waves[0][k] != waves[1][k]} == {"agenda", "rota"}

    def review(meter):
        first = meter.label.endswith("/1")
        target = waves[0 if first else 1]
        commands = [f"cat {MEMORY}"]
        names = sorted(target) if first else ["agenda", "rota"]
        for name in names:
            since = "" if first else f" --since {name}@{waves[0][name]}"
            prefix = "*" if first else "003-*"
            commands.extend(
                [
                    f"ws-git worktree add --trace{since} review/{name} {name}@{target[name]}",
                    f"cat review/{name}/.trace/index.md review/{name}/.trace/runs/{prefix}/run.md",
                ]
            )
        if not first and "proactive" in meter.label:
            names.append("dispatch")
        return ScriptedProvider(
            [
                round27.command(" && ".join(commands)),
                writes(MEMORY, "Monday" if first else "Thursday"),
                says(json.dumps(names)),
            ]
        )

    monkeypatch.setattr(round27, "ReviewProvider", review)
    for policy in round27.POLICY:
        round27.run_arm(tmp_path, "luna", policy)
    rows = grade(tmp_path)
    assert len(rows) == 4
    assert all(r["matched_heads"] and r["exact_runs"] and not r["extra"] for r in rows)
    assert all(r["current"] and r["receipt"] for r in rows[:3])
    assert rows[1]["incremental"] and rows[1]["changed"]
    assert not rows[3]["receipt"] and not rows[3]["current"] and rows[3]["changed"]
    assert "Unverified review receipt" in rows[3]["error"]
    assert not (tmp_path / "ledger.json").exists()
    save(tmp_path / "ledger.json", [{"reserved": True}])
    with pytest.raises(RuntimeError, match="reservation"):
        repeat(tmp_path, False)
    save(tmp_path / "ledger.json", [])
    repeat(tmp_path, False)
    assert load(tmp_path / "b3/waves.json") == waves
