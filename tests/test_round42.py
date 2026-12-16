"""A source can invalidate a watch even when its owner's file does not change."""

import json
from collections import Counter
from contextlib import closing

import pytest
from agex import Agent
from agex.providers.scripted import ScriptedProvider
from agex.record import dump_run
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.commons import Commons
from nontainer.conformance.corpus import says

from agex_lab.curator import HOME, MEMORY
from agex_lab.round27 import say
from agex_lab.round35_world import peers, seed
from agex_lab.round36_world import cases
from agex_lab.round38_review import user_text
from agex_lab.round42 import STUDY, annotation, design, effective, heads, present


def test_triples_and_controls():
    order = design()
    assert len(order) == len(set(order)) == 144
    for start in range(0, len(order), 3):
        trio = order[start : start + 3]
        assert len({g[:-1] for g in trio}) == 1
        assert {g[-1] for g in trio} == set(STUDY.arms)
    assert Counter(g[0] for g in order) == {"current": 48, "unrelated": 48, "stale": 48}
    for block in (1, 2):
        assert cases(effective("unrelated"), block, STUDY) == cases(
            "current", block, STUDY
        )
    assert effective("stale") == "stale"


def test_source_comparison_does_not_name_unlisted_peers():
    cursors = {"cedar": {"head": "one"}, "hidden": {"head": "x"}}
    assert annotation("auto", cursors, {"cedar": "one"}) == ""
    assert annotation("trust", cursors, {"cedar": "two"}) == ""
    note = annotation("auto", cursors, {"cedar": "two"})
    assert "hidden" not in note and "ws-git show cedar:.trace/index.md" in note
    assert annotation("always", {}, {}).count("ws-git") == 1
    assert "unavailable" in annotation("auto", cursors, {"cedar": None})
    assert "unavailable" in annotation("auto", {}, {"cedar": "one"})


def opening(store):
    with (
        closing(Commons(store, sessions=[*peers("B"), HOME], viewer="reader")) as view,
        store.open("reader", mounts=view.mounts) as ws,
    ):
        view.register(ws)
        with (
            present("auto"),
            closing(Agent(ScriptedProvider([says("ok")])).session(ws)) as session,
        ):
            assert session.say("hello").status == "completed"
            return user_text(dump_run(session.runs[-1]))


def test_source_only_change_delivered_once(tmp_path):
    if not hasattr(Commons, "skill_hint"):
        pytest.skip("Needs the Commons study SDK")
    db = tmp_path / "store"
    seed(db, "B", 1)
    with Store(db, traces={"agex": AgexTraces()}) as store:
        with store.open(HOME) as ws:
            ws.files.write(
                "cursors.json",
                json.dumps({k: {"head": v} for k, v in heads(store).items()}),
            )
            text = ws.files.read(MEMORY)
        revision = store.repo.branches.get(HOME)
        assert text.decode().strip() in opening(store)[0]
        assert opening(store) == ["hello"]
        with store.open("cedar") as ws:
            say(ws, "A routine change", says("Recorded"))
        note = opening(store)[0]
        assert "cedar has changed" in note and "New and updated lines" in note
        assert text.decode().strip() not in note
        assert opening(store) == ["hello"]
        assert store.repo.branches.get(HOME) == revision
        with store.open(HOME) as ws:
            assert ws.files.read(MEMORY) == text

        # Characterize the prototype's limitation. The warning stays identical
        # across further changes until the curator advances the cursor.
        with store.open("cedar") as ws:
            say(ws, "A second change before review", says("Recorded"))
        assert opening(store) == ["hello"]
        with store.open(HOME) as ws:
            ws.files.write(
                "cursors.json",
                json.dumps({k: {"head": v} for k, v in heads(store).items()}),
            )
        assert "Lines removed. No new lines." in opening(store)[0]
        with store.open("cedar") as ws:
            say(ws, "A change after review", says("Recorded"))
        assert "cedar has changed" in opening(store)[0]
