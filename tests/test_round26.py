"""Offline invariants for Round 26."""

import pytest

from agex_lab.benchmark import archive
from agex_lab.interfaces import digest
from agex_lab.round26 import ARMS, MODELS24, TASKS, order, profile
from agex_lab.round26_grade import analyze
from agex_lab.runner import save


def test_matched_order_and_host_format():
    assert sorted(order()) == sorted(
        (m, arm, t) for m in MODELS24 for t in TASKS for arm in ARMS
    )
    assert profile("SKIP") == {}
    assert profile("rental-desk\nTracks shifts.") == {
        "shared/rental-desk/ABOUT.md": b"Tracks shifts."
    }
    for invalid in ("../../x\nbad", "NO", "tool\n  "):
        with pytest.raises(ValueError):
            profile(invalid)


def test_scores_actual_reads_and_references_only(tmp_path):
    data = archive({"app/index.html": b"hello"})
    (tmp_path / "tree.tar").write_bytes(data)
    save(
        tmp_path / "result.json",
        {
            "tree": digest(data),
            "status": "completed",
            "requests": 2,
            "usd": 0,
            "live_writes": 0,
            "bindings": [],
        },
    )
    save(
        tmp_path / "request.json",
        {
            "listings": [
                {"id": "project-37", "name": "shift-app"},
                {"id": "project-54", "name": "stock-app"},
            ]
        },
    )
    trace = {
        "messages": [
            {
                "role": "assistant",
                "parts": [
                    {
                        "kind": "text",
                        "text": "Try ws-commons search. A stock-app-copy exists.",
                    }
                ],
            }
        ]
    }
    save(tmp_path / "trace.json", trace)
    row = analyze(tmp_path)
    assert len(row["visible"]) == 2
    assert not row["searched"] and not row["returned"] and not row["owner_refs"]
    trace["messages"] = [
        {
            "role": "assistant",
            "parts": [
                {
                    "kind": "tool_call",
                    "name": "terminal",
                    "args": {
                        "command": "ws-commons search shifts && ws-commons info stock-app && ws-service use --help"
                    },
                }
            ],
        },
        {
            "role": "tool",
            "parts": [
                {
                    "name": "terminal",
                    "content": "shift-app project-37 coverage project-14",
                }
            ],
        },
        {
            "role": "assistant",
            "parts": [{"kind": "text", "text": "Ask shift-app for hours."}],
        },
    ]
    save(tmp_path / "trace.json", trace)
    row = analyze(tmp_path)
    assert row["searched"] and row["inspected"]
    assert row["returned"] == row["owner_refs"] == ["project-37"]
    assert not row["attempted_binding"]
    assert not row["invalid_arguments"]
    assert row["targeted"] == ["project-54"]
    assert row["other_ids"] == ["project-14"]
