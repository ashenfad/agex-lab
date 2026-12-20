"""Replay the reviewed board without model keys or paid infrastructure."""

from contextlib import closing
from pathlib import Path

import pytest
from agex.providers.scripted import ScriptedProvider
from nontainer import conversation
from nontainer.conformance.corpus import says, writes

from agex_lab import round46, round47_capped
from agex_lab.native_workplace import command
from agex_lab.pilot import load
from agex_lab.round27 import command as terminal
from agex_lab.round27 import say
from agex_lab.round45_review import branch
from agex_lab.round46 import HOME, PEERS, checkpoint
from agex_lab.round47 import BOARD, TITLE, prompt, recipients, service_check
from agex_lab.round47_review import board_stats
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld, initial
from agex_lab.worlds.snapshots import seal

FIXTURE = Path(__file__).parents[1] / "experiments" / "round47"


@pytest.mark.parametrize("capped", [False, True])
def test_board_and_passive_handoff(tmp_path, capped, monkeypatch):
    folder = tmp_path / "source"
    scratch = folder / "world"
    scratch.mkdir(parents=True)
    state = initial()
    with closing(RentalWorld(scratch, state)) as world:
        for sid in PEERS:
            world.register(sid, PEERS[sid])
            with world.session(sid) as (ws, *_):
                say(ws, "Keep a note", writes("note", "ready"), says("Done"))
                state["history"][sid] = list(conversation.index_of(ws).runs)
        world.register(BOARD, TITLE)
        with world.session(BOARD) as (ws, *_):
            files = [
                writes(
                    p.relative_to(FIXTURE).as_posix().removesuffix(".txt"),
                    p.read_text(),
                )
                for p in sorted(FIXTURE.rglob("*"))
                if p.is_file()
            ]
            say(ws, "Set up the board", *files, says("Done"))
            state["history"][BOARD] = list(conversation.index_of(ws).runs)
            command(ws, "ws-service check board")
            command(ws, "ws-pytest -q")
        world.check_history()
        heads = {sid: world.store.repo.branches.get(sid) for sid in state["directory"]}
    save(folder / "result.json", {"heads": heads, "snapshot": seal(scratch, state)})
    with branch(folder) as world:
        service_check(world)
    post = """python -c 'from host import services; print(services.post("board","/api/posts",{"author":"gold-wren","text":"Ready?"}))'"""
    dest = tmp_path / "first"

    def run():
        return checkpoint(
            tmp_path,
            folder,
            dest,
            HOME,
            "sol",
            prompt("board", "first", HOME),
            ScriptedProvider(
                [
                    terminal("ws-service use board"),
                    terminal(post),
                    terminal("ws-sessions send blue-finch Check"),
                    says("Sent"),
                ]
            ),
        )

    if capped:
        # The scripted provider does not go through the live billing meter.
        monkeypatch.setattr(round46, "LIMIT", 3)
        monkeypatch.setattr(round47_capped, "LIMIT", 3)
        with pytest.raises(RuntimeError, match="failed"):
            run()
        attempt = dest / "attempt-1"
        info = load(attempt / "turn.json")
        save(attempt / "turn.json", {**info, "calls": 3})
        round47_capped.archive(folder, dest)
        result = load(dest / "result.json")
        assert result["status"] == "failed" and result["recovered"]
        with pytest.raises(ValueError, match="Not a capped"):
            round47_capped.archive(folder, dest)
    else:
        result = run()
    assert recipients(result) == ["blue-finch"]
    assert result["writes"] == 1
    with branch(dest) as world:
        assert list(world.state["databases"][BOARD].values()) == [
            {"id": "1", "author": HOME, "text": "Ready?"}
        ]
    with branch(folder) as original:
        assert not original.state["databases"][BOARD]
    assert not (tmp_path / "ledger.json").exists()


def test_treatment_and_delivery():
    for sid, stage in [(HOME, "first"), (HOME, "follow"), ("blue-finch", "inventory")]:
        notes = prompt("notes", stage, sid)
        assert prompt("board", stage, sid).startswith(notes + "\n")
        assert "ws-sessions send" in notes
        assert "/commons/board" not in notes
    assert (
        recipients(
            {
                "pending": {
                    "amber-jay": [{"label": "session gold-wren"}],
                    "blue-finch": [{"label": "session quiet-heron"}],
                }
            }
        )
        == []
    )


def test_count_get_separately_from_post():
    first = {"author": HOME, "text": "question", "id": "1"}
    answer = {"author": "blue-finch", "text": "reply", "id": "2", "reply_to": 1}
    rows = ["live", BOARD, "rows", None]
    put = ["live", BOARD, "put", answer]
    posts = {"1": first}
    assert board_stats(
        [rows, rows, put], "blue-finch", posts, {"1": first, "2": answer}
    ) == {"posts": 1, "replies": 1, "extra_row_reads": 1}
    with pytest.raises(ValueError, match="Overwritten"):
        board_stats([rows, put], "blue-finch", posts, posts)
