"""The file-tool treatment substitutes two names without changing the tools."""

from contextlib import closing

from agex import Agent
from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import calls, says

from agex_lab.round48 import STOCK
from agex_lab.round48_summary import friction
from agex_lab.round48b import NAMES, pairs, renamed, variant
from agex_lab.worlds.rental.world import RentalWorld, initial


def test_verb_first_replaces_names_and_dispatches(tmp_path):
    with closing(RentalWorld(tmp_path, initial())) as rental:
        rental.register(STOCK, STOCK)
        with rental.session(STOCK) as (_, _, tools, _, _):
            original = tools.tools()
        with variant(), rental.session(STOCK) as (ws, _, tools, primer, _):
            assert [t.name for t in tools.tools()] == [
                renamed(t.name) for t in original
            ]
            assert [t.parameters for t in tools.tools()] == [
                t.parameters for t in original
            ]
            for tool in tools.tools():
                assert not any(old in tool.description for old in NAMES)
            engine = ScriptedProvider(
                [
                    calls("write_file", path="draft", content="start"),
                    calls(
                        "edit_file", path="draft", old_string="start", new_string="end"
                    ),
                    says("ok"),
                ]
            )
            with closing(
                Agent(engine, primer=primer).session(ws, toolset=tools)
            ) as session:
                assert session.say("Edit").status == "completed"
                assert all(new in session._system().text for new in NAMES.values())
                assert not any(old in session._system().text for old in NAMES)
                assert ws.files.get("draft") == b"end"
        with rental.session(STOCK) as (_, _, tools, _, _):
            assert [t.name for t in tools.tools()] == [t.name for t in original]


def test_replays_are_independent(tmp_path):
    root = tmp_path / "deepseek/notes"
    rows = list(pairs(tmp_path, tmp_path / "source"))
    assert len(rows) == 10
    assert (root / "stock", root / "manual/book") in rows
    assert (root / "stock", root / "wake/book") in rows
    assert (root / "wake/book", root / "wake/dashboard") in rows
    assert all("renamed" not in parent.parts for parent, _ in rows)


def test_telemetry_excludes_mentions():
    parts = [
        {
            "kind": "tool_call",
            "name": "terminal",
            "args": {
                "command": "ws-sessions send b 'ws-service refresh kit'; ws-service call --help; "
                "ws-service call offers GET /api/a && ws-service call offers GET /api/b"
            },
        },
        {
            "kind": "tool_result",
            "name": "file_edit",
            "is_error": True,
            "content": "there is no tool named 'file_edit'",
        },
        {"kind": "tool_call", "name": "edit_file", "args": {}},
    ]
    parts.append(
        {
            "kind": "tool_result",
            "name": "terminal",
            "is_error": False,
            "content": "Unknown Commons service.\nUnknown Commons service.",
        }
    )
    row = friction({"messages": [{"parts": parts}]}, True)
    assert row["file_calls"] == row["name_errors"] == row["inverted"] == 1
    assert row["unknown_service"] == 2
    assert row["one_off"] == 2 and row["refresh"] == 0
