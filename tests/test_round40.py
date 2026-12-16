"""Cover both freshness cues, the actual SDK listing and matched reader inputs."""

from itertools import product

import pytest

from agex_lab.pilot import load
from agex_lab.round35 import label_for
from agex_lab.round36 import trial
from agex_lab.round36_audit import score
from agex_lab.round36_world import STATES, prepare
from agex_lab.round40 import CHECK, DATE, NOTES, STUDY, design
from agex_lab.round40_review import annotate, observe
from agex_lab.runner import save


def test_design_and_cues():
    groups = design()
    assert len(set(groups)) == len(groups) == 128
    for i in range(0, len(groups), 8):
        batch = groups[i : i + 8]
        assert len({g[1:4] for g in batch}) == 1
        assert {(g[0], g[-1]) for g in batch} == set(product(STATES, NOTES))
    assert STUDY.fixed_reminder == "cited"
    assert STUDY.presentation is None
    assert NOTES == {"pin": "", "date": DATE, "check": CHECK, "both": DATE + CHECK}


def test_guidance_is_not_tool_exposure():
    trace = {"messages": [{"role": "user", "parts": [{"kind": "text", "text": CHECK}]}]}
    _, data = observe(trace, "check")
    assert not data["index_command"]
    trace["messages"].append(
        {
            "role": "assistant",
            "parts": [
                {
                    "kind": "tool_call",
                    "args": {"command": "ws-git show memory:MEMORY.md 2>/dev/null"},
                }
            ],
        }
    )
    _, data = observe(trace, "check")
    assert data["bad_literal"] and not data["address_error"]
    assert not data["missing_local_memory"]
    trace["messages"].append(
        {
            "role": "tool",
            "parts": [
                {
                    "kind": "tool_result",
                    "content": "cat: shared/memory/MEMORY.md: No such file or directory",
                }
            ],
        }
    )
    assert observe(trace, "check")[1]["missing_local_memory"]
    with pytest.raises(ValueError, match="Wrong cue"):
        observe(trace, "pin")


def test_source_citation_and_mounted_listing(tmp_path):
    try:
        refs = prepare(tmp_path, 1, STUDY)
    except ValueError as exc:
        if "recursive listing guidance" in str(exc):
            pytest.skip("Needs recursive listing guidance")
        raise
    save(tmp_path / "manifest.json", {"sources": {"1": refs}})
    rows = []
    for arm in NOTES:
        group = ("stale", 1, "sol", "port", arm)
        trial(tmp_path, False, group, STUDY)
        row = score(tmp_path, group, [], STUDY)
        assert row["direct"] and row["latest"] and row["strict"]
        rows.append(row)
    checked = list(annotate(tmp_path, rows))
    assert all(r["index_command"] for r in checked)
    assert all(r["mounted_listing"] for r in checked)
    with pytest.raises(ValueError, match="Unmatched inputs"):
        list(annotate(tmp_path, rows[:-1]))
    path = tmp_path / label_for(group) / "trace.json"
    trace = load(path)
    for msg in trace["messages"]:
        if msg["role"] == "user":
            for part in msg["parts"]:
                if part["kind"] == "text":
                    part["text"] = part["text"].replace(DATE, "")
    save(path, trace)
    with pytest.raises(ValueError, match="Unexpected memory contents"):
        score(tmp_path, group, [], STUDY)
