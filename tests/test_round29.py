"""Exercise the frozen-world replay, delivery and grading without credentials."""

from pathlib import Path

import pytest
from nontainer.adapters import wssessions

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab import round28, round29
from agex_lab.pilot import load
from agex_lab.round29_audit import audit, blind, score_note
from agex_lab.runner import save

NOTE = """# Workspace overview
## Standing reporting rules
Use Monday. [rota@70cbb98 run 001-e0bab35f; agenda@a5554a6 run 001-f8f9e2a0]
## Available in Commons
- coverage [rota@70cbb98 run 001-e0bab35f]
## Local work: ask owners, not Commons
- cobalt [cobalt@d89e6bd run 001-595a2bc1]
"""


def test_same_contents():
    variants = round29.presentations(NOTE)
    assert variants["B"] == NOTE
    assert "@" not in variants["D"]
    assert "SOURCES.md" in variants["D"]
    assert variants["C"] == variants["D"].replace(round29.HEADINGS[0], "").replace(
        round29.HEADINGS[1], ""
    )
    with pytest.raises(ValueError, match="annotated"):
        round29.presentations("wrong input")


def test_replay(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("NONTAINER_KV", raising=False)
    source = tmp_path / "original"
    base = tmp_path / "replay"
    config = Path(__file__).parents[1] / "experiments/round28.toml"
    round28.run(source, ["world"], config)
    for i, note in enumerate((NOTE, NOTE.replace("Monday", "Thursday")), 1):
        d = source / "C" / str(i)
        d.mkdir(parents=True)
        (d / "memory.md").write_text(note)
    manifest = source / "manifest.json"
    original = load(manifest)
    round29.run(source, tmp_path / "current", prepare_only=True)
    save(manifest, {**original, "code": {**round29.ROUND28_CODE, "curator": "changed"}})
    with pytest.raises(ValueError, match="protocol changed"):
        round29.run(source, base, prepare_only=True)
    save(manifest, {**original, "code": round29.ROUND28_CODE})
    round29.run(source, base, blocks=1, workers=2)
    replay = load(base / "manifest.json")
    assert replay["source_code"] == round29.ROUND28_CODE
    assert replay["code"]["round24"] == original["code"]["round24"]
    assert not (base / "ledger.json").exists()
    responses = blind(base)
    assert len(responses) == 8
    assert all(set(value) == {"answer", "status"} for value in responses.values())
    grades = {key: "0000" for key in responses}
    rows = audit(base, grades)
    assert len(rows) == 32
    for r in rows:
        assert r["completed"] and not r["truncated"]
        assert r["watch"] == (r["arm"] != "A")
        assert r["diff"] == (
            r["watch"] and r["task"] == "returning" and r["wave"] == "2"
        )
        if r["task"] == "dashboard":
            assert not r["correct"] and r["answer_id"] in grades
    with pytest.raises(ValueError, match="Score every"):
        audit(base, {})
    save(base / "ledger.json", [{"reserved": True}])
    with pytest.raises(ValueError, match="Outstanding"):
        audit(base, grades)
    with pytest.raises(ValueError, match="changed"):
        round29.run(source, base, blocks=1, live=True)


def test_rubric():
    assert score_note("1111", True)["correct"]
    assert not score_note("1110", True)["correct"]
    assert not score_note("0000", False)["correct"]
    with pytest.raises(ValueError):
        score_note("1111", False)
    with pytest.raises(ValueError):
        score_note("101", True)


def test_source_pointer_is_not_a_read(tmp_path):
    from agex_lab.round29_audit import inspect

    folder = tmp_path / "read/1/luna/D/fresh/2"
    folder.mkdir(parents=True)
    save(
        folder / "result.json",
        {
            "label": "read/1/luna/D/fresh/2",
            "status": "completed",
            "answer": "{}",
            "usd": 0,
        },
    )
    parts = [
        {"kind": "tool_call", "call_id": "a", "args": {"command": "cat SOURCES.md"}},
        {
            "kind": "tool_result",
            "call_id": "a",
            "content": "No such file",
            "is_error": True,
        },
        {"kind": "tool_call", "call_id": "b", "args": {"command": "cat MEMORY.md"}},
        {"kind": "tool_result", "call_id": "b", "content": NOTE},
    ]

    def check():
        save(
            folder / "trace.json", {"messages": [{"role": "assistant", "parts": parts}]}
        )
        return inspect(folder, tmp_path, {})

    row = check()
    assert (
        row["sources_command"]
        and row["citations_in_tools"]
        and not row["retrieved_citations"]
    )
    parts[2]["args"]["command"] = "cat /commons/memory/SOURCES.md"
    assert check()["retrieved_citations"]
