"""Round 48 controls use scripted conversations and real service dispatch."""

from contextlib import closing

import pytest
from agex.providers.scripted import ScriptedProvider
from nontainer import conversation
from nontainer.conformance.corpus import says, writes

from agex_lab.pilot import load
from agex_lab.round27 import command, say
from agex_lab.round45_review import branch
from agex_lab.round48 import (
    BOOK,
    HOME,
    MODES,
    REVIEW,
    STOCK,
    TEAM,
    checkpoint,
    triggers,
)
from agex_lab.round48_review import dependency_test, prep, staging
from agex_lab.runner import save
from agex_lab.worlds.rental.scenario import DAY, EMPTY, OTHER, booking, wanted
from agex_lab.worlds.rental.world import RentalWorld, initial
from agex_lab.worlds.snapshots import seal


def test_policy():
    rows = wanted(7)
    assert prep(rows, DAY) == {"N:pump": 30, "S:lift": 10, "S:pump": 20}
    assert [staging(rows, d, prep(rows, d)) for d in (DAY, OTHER, EMPTY)] == [
        ["bk1"],
        ["bk3"],
        [],
    ]
    rows["inventory"]["stk1"]["held"] = 0
    assert wanted(7)["inventory"]["stk1"]["held"] == 2  # Only this copy changed.
    assert staging(rows, DAY, prep(rows, DAY)) == []
    for key, time, cancel in [
        ("z", 609, False),
        ("a", 509, False),
        ("b", 610, False),
        ("c", 500, True),
    ]:
        rows["reservations"][key] = booking(key, "N", "lift", 1, time, 700, 0, cancel)
    assert staging(rows, DAY, prep(rows, DAY)) == ["a", "z"]


def test_only_new_messages_on_assigned_edge():
    old = {"label": "session " + STOCK, "id": "old"}
    other = {"label": "session " + HOME, "id": "other", "text": "@quiet-heron"}
    assert not triggers({BOOK: [old]}, {BOOK: [old, other]}, 0)
    assert triggers({BOOK: [old]}, {BOOK: [other, dict(old, id="new")]}, 0) == ["new"]
    assert triggers({}, {}, 2) == []


def setup(folder):
    scratch = folder / "world"
    scratch.mkdir(parents=True)
    state = initial()
    with closing(RentalWorld(scratch, state)) as world:
        for sid in TEAM:
            world.register(sid, sid)
            with world.session(sid) as (ws, *_):
                say(ws, "Keep a note", writes("note", "ready"), says("Done"))
                state["history"][sid] = list(conversation.index_of(ws).runs)
        world.store.inbox(BOOK).put(
            "Old", kind="event", label="session " + STOCK, passive=True
        )
        heads = {sid: world.store.repo.branches.get(sid) for sid in TEAM}
    save(folder / "result.json", {"heads": heads, "snapshot": seal(scratch, state)})


def test_paired_wakes_and_real_dependencies(tmp_path):
    parent = tmp_path / "parent"
    setup(parent)

    def step(prev, folder, i, mode, *steps):
        return checkpoint(
            tmp_path,
            prev,
            folder,
            "sol",
            "notes",
            i,
            mode,
            ScriptedProvider([*steps, says("Done")]),
        )

    def offer(name):
        return [
            writes(f"shared/{name}/ABOUT.md", name),
            writes(
                f"shared/{name}/service.toml",
                f'[service]\nroutes = ["GET /api/{name}"]\n',
            ),
        ]

    idle = tmp_path / "idle"
    assert step(parent, idle, 0, "seed")["trigger"] == []
    with pytest.raises(ValueError, match="No authorized"):
        step(idle, tmp_path / "denied", 1, "wake")
    stock = tmp_path / "stock"
    handoff = step(
        parent,
        stock,
        0,
        "seed",
        writes("app/api/prep.py", "def get(req):\n    return {}\n"),
        *offer("prep"),
        command(f"ws-sessions send {BOOK} Hello"),
        command(f"ws-sessions send {BOOK} Again"),
    )
    assert len(handoff["trigger"]) == 2
    for mode in MODES:
        desk = tmp_path / mode / "book"
        book = step(
            stock,
            desk,
            1,
            mode,
            command("ws-service use prep"),
            writes(
                "app/api/staging.py",
                "from host import services\ndef get(req):\n    return ['bk5'] if services.get('prep','/api/prep').get('S:lift')==90 else []\n",
            ),
            *offer("staging"),
            command(f"ws-sessions send {HOME} Ready"),
        )
        assert book["parent"] == handoff["snapshot"]
        text = str(load(desk / "trace.json")["messages"])
        assert (
            "Hello" in text
            and "Again" in text
            and ("Approved staging handoff ready." in text) == (mode == "wake")
        )
        assert (REVIEW in text) == (mode == "manual")
        dashboard = desk.parent / "dashboard"
        end = step(
            desk,
            dashboard,
            2,
            mode,
            command("ws-service use staging"),
            writes(
                "app/api/dashboard.py",
                "from host import services\ndef get(req):\n    return {'stage':services.get('staging','/api/staging')}\n",
            ),
        )
        assert not end["trigger"]
        assert step(desk, dashboard, 2, mode) == end
        report = dependency_test(dashboard)
        assert all(
            report[k]
            for k in ("stock_to_book", "stock_to_dashboard", "book_to_dashboard")
        )
    with branch(stock) as world:
        assert len(world.store.inbox(BOOK).pending()) == 3
    assert not (tmp_path / "ledger.json").exists()
