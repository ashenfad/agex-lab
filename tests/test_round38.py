"""Protect the SDK default, historical reader inputs and paired diagnostics."""

from types import SimpleNamespace

import pytest
from nontainer.commons import Commons

from agex_lab import round37, round38
from agex_lab.ergonomics import sdk
from agex_lab.pilot import load
from agex_lab.primers import with_commons
from agex_lab.round31 import READERS
from agex_lab.round35 import label_for
from agex_lab.round35_world import primer
from agex_lab.round36 import reader_primer, trial
from agex_lab.round36_audit import score
from agex_lab.round36_world import ORIGINAL_STUDY, prepare
from agex_lab.round38_review import memory, user_text
from agex_lab.runner import save


def test_uses_enabled_view_unless_explicitly_overridden():
    view = SimpleNamespace(primer="from SDK")
    assert with_commons("role", view) == "role\nfrom SDK"
    assert with_commons("role", view, override="") == "role"
    assert with_commons("role", view, override="variant") == "role\nvariant"
    assert reader_primer(view, round38.STUDY).endswith("\nfrom SDK")
    assert sorted(round38.design()) == sorted(round37.design())


def test_memory_observations_exclude_delivered_watch_and_answer():
    trace = {
        "messages": [
            {
                "role": "user",
                "parts": [
                    {"kind": "text", "text": "Initial contents\n# Around the workspace"}
                ],
            },
            {
                "role": "assistant",
                "parts": [{"kind": "text", "text": "unknown session 'memory'"}],
            },
        ]
    }
    assert not any(memory(trace).values())
    trace["messages"].append(
        {
            "role": "assistant",
            "parts": [
                {
                    "kind": "tool_call",
                    "args": {
                        "command": "cat /commons/memory/MEMORY.md && ws-watch read .memory:shared/memory/MEMORY.md"
                    },
                },
                {
                    "kind": "tool_call",
                    "args": {"command": "ws-git show .memory:shared/memory/MEMORY.md"},
                },
            ],
        }
    )
    trace["messages"].append(
        {
            "role": "tool",
            "parts": [
                {
                    "kind": "tool_result",
                    "content": "# Around the workspace\nunknown session or store tag 'memory'\npath 'MEMORY.md' does not exist in '.memory'",
                },
            ],
        }
    )
    assert all(memory(trace).values())
    assert len(user_text(trace)) == 1


@pytest.mark.skipif(
    not hasattr(Commons, "skill_hint"), reason="Requires SDK skill discovery"
)
def test_rerun_preserves_inputs_except_commons_guidance(tmp_path):
    for study in (ORIGINAL_STUDY, round37.STUDY):
        assert reader_primer(Commons, study) == primer("B", "reminder")
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    try:
        sources = {str(i): prepare(old, i, round37.STUDY) for i in (1, 2)}
    except ValueError as exc:
        if "recursive listing guidance" in str(exc):
            pytest.skip("Requires SDK recursive listing guidance")
        raise
    manifest = {
        "sources": sources,
        "models": READERS,
        "order": round37.design(),
        "sdk": sdk(),
    }
    save(old / "manifest.json", manifest)
    assert round38.copy_sources(old, new) == sources
    save(new / "manifest.json", {"sources": sources})
    group = ("stale", 1, "deepseek", "port", "cited")
    for path, study in ((old, round37.STUDY), (new, round38.STUDY)):
        trial(path, False, group, study)
        assert score(path, group, [], study)["supported"]
    left, right = (root / label_for(group) for root in (old, new))
    assert user_text(load(left / "trace.json")) == user_text(load(right / "trace.json"))
    before, after = (load(root / "input.json") for root in (left, right))
    before["system"] = before["system"].replace(Commons.skill_hint, Commons.primer)
    assert before == after
    after["system"] += Commons.skill_hint
    save(right / "input.json", after)
    with pytest.raises(ValueError, match="Unexpected Commons guidance"):
        score(new, group, [], round38.STUDY)
