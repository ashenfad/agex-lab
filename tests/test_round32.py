"""Debriefs copy only completed conversations, after grading, with tools off."""

import asyncio

import pytest
from nontainer.adapters import wssessions

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from agex_lab import round31, round32
from agex_lab.pilot import load
from agex_lab.round27 import command
from agex_lab.round30_audit import blind
from agex_lab.round31_audit import report
from agex_lab.round32_audit import anonymous, compare
from agex_lab.runner import save


def test_offline(tmp_path, monkeypatch):
    for key in ("NONTAINER_KV", "OPENAI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    for stage in ("curate", "read"):
        round31.run(tmp_path, stage=stage, workers=2, blocks=1)
    with pytest.raises(FileNotFoundError):
        round32.run(tmp_path, workers=2)
    assert not (tmp_path / "debrief").exists()
    report(tmp_path, {key: "0000" for key in blind(tmp_path)})
    with pytest.raises(ValueError, match="mode"):
        round32.run(tmp_path, live=True)
    plans = list(round32.histories(tmp_path))
    before = round32.snapshot(tmp_path, plans)
    reports = round32.run(tmp_path, workers=2)
    assert len(reports) == 26
    assert sum(r["waves"] == [1, 2] for r in reports) == 10
    assert all(r["answer"] == "Offline feedback." and not r["error"] for r in reports)
    assert reports == round32.run(tmp_path, workers=2)
    ids = anonymous(tmp_path)
    with pytest.raises(ValueError, match="exactly once"):
        compare(tmp_path, {})
    with pytest.raises(ValueError, match="Invalid code"):
        compare(tmp_path, {k: "001" for k in ids})
    history = compare(tmp_path, {k: "101" for k in ids})
    assert len(history) == 26
    assert all(r["listing"] and r["top_listing"] and not r["clipping"] for r in history)
    assert sum(r["waves"] for r in history) == 36
    assert len((tmp_path / "debrief/comparison.csv").read_text().splitlines()) == 27
    assert round32.snapshot(tmp_path, plans) == before
    assert load(tmp_path / "debrief/ledger.json") == []
    assert not (tmp_path / "ledger.json").exists()
    messages = round32.fork(tmp_path, "read/1/sol/A/returning", [1, 2])
    assert [m.role for m in messages].count("user") == 3
    assert messages[-1].text == round32.PROMPT
    assert "ws-git" not in round32.PROMPT
    assert "ws-git" not in round32.SYSTEM
    assert any(m.role == "tool" for m in messages)
    (tmp_path / "baseline.csv").write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        round32.run(tmp_path)


def test_skip_unfinished(tmp_path):
    save(tmp_path / "notes.json", [])
    save(
        tmp_path / "effort.json",
        [
            {"label": "read/1/sol/C/returning/1", "stop": "completed"},
            {"label": "read/1/sol/C/returning/2", "stop": "limit"},
            {"label": "read/1/deepseek/S/fresh/2", "stop": "completed"},
        ],
    )
    assert list(round32.histories(tmp_path)) == [
        ("read/1/deepseek/S/fresh", "deepseek", [2])
    ]


def test_no_tools():
    class Stub(ScriptedProvider):
        async def stream(self, messages, tools, settings):
            assert tools == ()
            async for event in super().stream(messages, tools, settings):
                yield event

    prompt = round32.Message(
        id="ask", role="user", parts=(round32.Text(text="Feedback?"),)
    )
    assert asyncio.run(round32.ask(Stub([says("Quick.")]), [prompt])) == "Quick."
    with pytest.raises(ValueError, match="tool request"):
        asyncio.run(round32.ask(Stub([command("ls")]), [prompt]))


def test_cached_endpoint_failure_cannot_pass_on_resume(tmp_path, monkeypatch):
    name = "read/1/sol/A/returning"
    path = tmp_path / "debrief" / name / "feedback.json"
    path.parent.mkdir(parents=True)
    save(
        path,
        {
            "name": name,
            "model": "sol",
            "waves": [1, 2],
            "answer": None,
            "error": "Missing debrief",
            "usd": 0.001,
        },
    )
    monkeypatch.setattr(round32, "fork", lambda *args: pytest.fail("retry"))
    with pytest.raises(RuntimeError, match="Missing debrief"):
        round32.collect(tmp_path, True, name, "sol", [1, 2])
