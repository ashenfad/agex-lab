"""Check delivered instructions and shell output, including unchanged surfaces."""

from contextlib import closing
from itertools import product

import pytest
from nontainer import Store, wswatch
from nontainer.commons import Commons

from agex_lab.round36 import trial
from agex_lab.round36_audit import score
from agex_lab.round36_world import STATES, prepare
from agex_lab.round39 import ARMS, HINT, PATH, PLAIN, READ, STUDY, design, presentation
from agex_lab.round39_review import annotate, observe
from agex_lab.runner import save


def test_design():
    groups = design()
    assert len(groups) == len(set(groups)) == 128
    for i in range(0, 128, 8):
        batch = groups[i : i + 8]
        assert len({g[1:4] for g in batch}) == 1
        assert {(g[0], g[4]) for g in batch} == set(product(STATES, ARMS))


def test_watch_command_is_scoped_and_bounded():
    render = wswatch._render
    local = render(None, "abc", command=lambda: "cat /workspace/mine")
    with presentation("watch"):
        assert (
            wswatch._render(None, "abc", command=lambda: "cat /workspace/mine") == local
        )
        for before in (None, "previous"):
            for mode in ("additions", "snapshot", "diff"):
                text = wswatch._render(before, "fresh", mode, command=lambda: READ)
                assert text.count(HINT) == 1 and "fresh" in text
        for size in [wswatch._MAX_CHARS - 25, wswatch._MAX_CHARS + 1]:
            text = wswatch._render(None, "x" * size, command=lambda: READ)
            assert len(text) <= wswatch._MAX_CHARS and text.count(READ) == 1
    assert wswatch._render is render


def test_only_text_listing_changes(tmp_path):
    with Store(tmp_path / "db") as store:
        with store.open("author") as ws:
            ws.files.write("shared/alpha/ABOUT.md", "# Alpha\nA test.\n")
        with (
            closing(Commons(store, sessions=["author"], viewer="reader")) as view,
            store.open("reader", mounts=view.mounts) as ws,
        ):
            view.register(ws)

            def results():
                return [
                    ws.terminal("ws-commons " + part).stdout
                    for part in (
                        "ls",
                        "ls --json",
                        "ls --jsonl",
                        "info alpha",
                        "search Alpha",
                        "help",
                    )
                ]

            original = results()
            with presentation("control"):
                control = results()
                assert control[0].startswith("alpha\tauthor\t")
                assert control[1:] == original[1:]
            with presentation("listing"):
                changed = results()
                assert changed[0] == "/commons/alpha/" + control[0][len("alpha") :]
                assert changed[1:] == original[1:]
                assert (
                    ws.terminal("ws-commons ls | grep '^/commons/'").stdout
                    == changed[0]
                )
            assert results() == original


def test_matched_rehearsal(tmp_path):
    try:
        refs = prepare(tmp_path, 1, STUDY)
    except ValueError as exc:
        if "recursive listing guidance" in str(exc):
            pytest.skip("Requires SDK recursive listing guidance")
        raise
    save(tmp_path / "manifest.json", {"sources": {"1": refs}})
    rows = []
    for arm in ARMS:
        group = ("stale", 1, "sol", "mill", arm)
        trial(tmp_path, False, group, STUDY)
        rows.append(score(tmp_path, group, [], STUDY))
    checked = list(annotate(tmp_path, rows))
    for row in checked:
        assert row["correct"] and row["direct"] and row["supported"]
        assert row["listing_seen"] and row["watch_return"]
        assert row["path_seen"] == (row["arm"] in ("listing", "both"))
    with pytest.raises(ValueError, match="Unmatched"):
        list(annotate(tmp_path, rows[1:]))


def test_inbox_is_not_a_tool_read():
    trace = {"messages": [{"role": "user", "parts": [{"kind": "text", "text": HINT}]}]}
    _, data = observe(trace, "both")
    assert not data["watch_read"] and not data["listing_seen"]
    with pytest.raises(ValueError, match="Unexpected"):
        observe(trace, "control")
    for i, (cmd, output) in enumerate(
        [
            ("ws-git show memory:MEMORY.md", "unknown session or store tag 'memory'"),
            ("ws-commons ls", PATH + "About"),
            (READ, "# Around the workspace"),
        ]
    ):
        trace["messages"].extend(
            [
                {
                    "role": "assistant",
                    "parts": [
                        {"kind": "tool_call", "call_id": i, "args": {"command": cmd}}
                    ],
                },
                {
                    "role": "tool",
                    "parts": [{"kind": "tool_result", "call_id": i, "content": output}],
                },
            ]
        )
    _, data = observe(trace, "both")
    assert data["path_seen"] and data["bad_before_listing"]
    assert data["address_error"] and data["watch_after_error"]
    assert PLAIN not in PATH
