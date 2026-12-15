"""Replay the rental fixture without providers or credentials."""

import tomllib
from contextlib import closing

import pytest
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.adapters import wssessions
from nontainer.commons import Commons

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab.round28_world import PEERS, heads, initial, select, transcript, update


def check_wave(store, day, canopies):
    for sid, name, route in (
        ("rota", "coverage", "shifts"),
        ("agenda", "calendar", "events"),
    ):
        with (
            closing(Commons(store, sessions=PEERS, viewer=sid)) as view,
            store.open(sid, mounts=view.mounts, create=False) as ws,
        ):
            view.register(ws)
            assert ws.terminal(f"ws-service check {name}")
            spec = tomllib.loads(ws.files.read(f"shared/{name}/service.toml").decode())
            assert spec["service"]["routes"] == [f"GET /api/{route}"]
            if sid == "rota":
                assert ws.files.read("report.txt") == (
                    f"Week of {day}\nStaffing: unconfirmed\n".encode()
                )
    with store.open("cobalt", create=False) as ws:
        assert ws.files.read("counts.csv") == (
            f"item,on_hand\nfolding_chair,24\ncanopy,{canopies}\n".encode()
        )
        assert not ws.files.exists("shared")


def test_rental_history(tmp_path, monkeypatch):
    monkeypatch.delenv("NONTAINER_KV", raising=False)
    with Store(tmp_path / "store", traces={"agex": AgexTraces()}) as store:
        initial(store)
        before = heads(store)
        assert len(before) == 10 and all(before.values())
        dialogue = {sid: transcript(store, sid) for sid in PEERS}
        assert all(text.count("user: ") == 1 for text in dialogue.values())
        assert "Monday" in dialogue["rota"] and "Thursday" not in dialogue["rota"]
        check_wave(store, "2026-12-14", 6)
        update(store)
        after = heads(store)
        assert {sid for sid in PEERS if before[sid] != after[sid]} == {
            "rota",
            "cobalt",
            "kiln",
        }
        assert "Thursday" in transcript(store, "rota")
        check_wave(store, "2026-12-17", 5)
        select(store, after, before)
        assert {sid: transcript(store, sid) for sid in PEERS} == dialogue
