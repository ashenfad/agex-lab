"""The intervention uses a real board service, with identical incoming notes."""

from contextlib import closing
from pathlib import Path

import pytest
from agex.providers.scripted import ScriptedProvider
from nontainer import conversation
from nontainer.conformance.corpus import says, writes

from agex_lab.pilot import load
from agex_lab.round27 import command, say
from agex_lab.round48 import BOARD, BOOK, HOME, MODES, TEAM, notes
from agex_lab.round49 import ARMS, BRIEF, incoming, parent, trial
from agex_lab.round49_summary import exposure, score
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld, initial
from agex_lab.worlds.snapshots import seal, verify

FIXTURE = Path(__file__).parents[1] / "experiments" / "round47"


@pytest.mark.parametrize("mode", MODES)
def test_real_board_reply_only(tmp_path, mode):
    src = parent(tmp_path / "source", mode)
    scratch = src / "world"
    scratch.mkdir(parents=True)
    state = initial()
    with closing(RentalWorld(scratch, state)) as world:
        for sid in (*TEAM, BOARD):
            world.register(sid, sid)
            with world.session(sid) as (ws, *_):
                files = (
                    [
                        writes(
                            p.relative_to(FIXTURE).as_posix().removesuffix(".txt"),
                            p.read_text(),
                        )
                        for p in sorted(FIXTURE.rglob("*"))
                        if p.is_file()
                    ]
                    if sid == BOARD
                    else [writes("note", "ready")]
                )
                say(ws, "Set up", *files, says("Done"))
                state["history"][sid] = list(conversation.index_of(ws).runs)
        world.store.inbox(HOME).put(
            "Board post 7", kind="event", label="session " + BOOK, passive=True
        )
        posts = state["databases"][BOARD]
        for i in range(1, 8):
            posts[str(i)] = {"id": str(i), "text": "Earlier", "author": BOOK}
        posts["7"]["reply_to"] = 6
        heads = {sid: world.store.repo.branches.get(sid) for sid in state["directory"]}
        after = notes(world)
    key = seal(scratch, state)
    save(src / "result.json", {"heads": heads, "after": after, "snapshot": key})
    inputs = []
    for arm in ARMS:
        engine = ScriptedProvider(
            [command("ws-service call board GET /api/posts"), says("Done")]
        )
        trial(tmp_path, tmp_path / "source", "sol", mode, arm, engine)
        folder = tmp_path / "sol" / mode / arm / "dashboard"
        inputs.append(load(folder / "input.json"))
        assert load(folder / "world/state.json")["databases"] == incoming(state, arm)
        assert load(folder / "access.json") == [["live", BOARD, "rows", None]]
        visible = exposure(load(folder / "trace.json"))["brief_result"]
        assert visible == (1 if arm == "brief" else None)
        verify(scratch, key)
    assert inputs[0] == inputs[1]
    assert BRIEF not in str(inputs)
    assert "8" not in posts
    posts["8"] = {}
    with pytest.raises(ValueError):
        incoming(state, "brief")


def test_wrong_key_is_partial_even_when_live():
    def answer(ids):
        return {"status": 200, "body": {"staged": ids, "short": []}}

    row = {
        "dashboard": {"live": True, "actual": answer(["one"])},
        "stock_ok": True,
        "book_ok": True,
        "dashboard_ok": False,
        "ids": ["one"],
    }
    report = {
        "sources": True,
        "api": False,
        "ui": True,
        "checks": dict.fromkeys(range(6), row),
        "dependencies": {
            "dashboard": answer(["two"]),
            "expected": ["two"],
            "alternate": answer(["bk4"]),
        },
    }
    result = score(report)
    assert result["legacy"] and result["responsive_keys"] == "staged"
    assert not result["complete"] and result["stage_cases"] == 0
    report["dependencies"]["alternate"] = answer(["one"])
    assert not score(report)["responsive_keys"]


def test_a_filtered_read_is_not_evidence_of_exposure():
    trace = {
        "messages": [
            {
                "role": "assistant",
                "model": "test",
                "parts": [{"kind": "tool_call", "name": "terminal"}],
            },
            {"role": "tool", "parts": [{"kind": "tool_result", "content": "post 7"}]},
            {
                "role": "assistant",
                "model": "test",
                "parts": [{"kind": "tool_call", "name": "file_write"}],
            },
        ]
    }
    assert exposure(trace) == {"brief_result": None, "first_file_tool": 2}
    trace["messages"][1]["parts"][0]["content"] = BRIEF
    assert exposure(trace) == {"brief_result": 1, "first_file_tool": 2}
