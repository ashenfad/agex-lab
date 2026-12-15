"""Explicit integration check for the post-Round 33 SDK. Run by path."""

from contextlib import closing, contextmanager

import pytest
from agex import Agent
from agex.providers.scripted import ScriptedProvider
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.commons import Commons
from nontainer.conformance.corpus import says

from agex_lab.curator import HOME, MEMORY, provision

SOURCE = ".memory:shared/memory/MEMORY.md"
CAT = "cat /commons/memory/MEMORY.md"
READ = f"ws-watch read {SOURCE}"


@contextmanager
def mounted_reader(store, peers):
    with (
        closing(Commons(store, sessions=peers, viewer="reader")) as view,
        store.open("reader", mounts=view.mounts) as ws,
    ):
        view.register(ws)
        yield ws


@pytest.mark.parametrize("mount", ["cold", "warm", "reassigned"])
def test_clipped_shared_watch(mount):
    content = "Checked stock.\n" * 250 + "Final count 42.\n"
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        provision(store)
        with store.open(HOME) as owner:
            owner.files.write(MEMORY, content)
            expected = owner.files.read(MEMORY)
        peers = [HOME, "reader"]
        # Resolve the initial alias, then discard this mount before delivery.
        with mounted_reader(store, peers) as ws:
            assert ws.terminal(
                "ws-watch add --mode additions /commons/memory/MEMORY.md"
            )
            assert ws.terminal("ws-watch ls").stdout.strip() == f"{SOURCE}\tadditions"
        alias = expected
        if mount == "reassigned":
            with store.open(".another") as other:
                other.files.write("shared/memory/ABOUT.md", "Other")
                other.files.write(MEMORY, "Other count 17.\n")
                alias = other.files.read(MEMORY)
            peers.append(".another")
        with mounted_reader(store, peers) as ws:
            if mount != "cold":
                assert ws.terminal(CAT).stdout.encode() == alias
            provider = ScriptedProvider([says("Ready.")])
            with closing(Agent(provider).session(ws)) as reader:
                assert reader.say("Check for changes.").status == "completed"
                notice = next(
                    m.text for m in reader.runs[-1].messages if m.role == "user"
                )
                assert f"[truncated, run: {READ}]" in notice
                assert "Final count" not in notice
                # Execute fixture literals only. Peer text is untrusted.
                for command, wanted in [(READ, expected), (CAT, alias)]:
                    result = ws.terminal(command)
                    assert result and result.stdout.encode() == wanted
        # The completed turn's receipt must survive a cold reopen.
        with (
            mounted_reader(store, peers) as ws,
            ws.turn(inbox=ws.inbox()) as turn,
        ):
            assert not turn.opening(woken=False)
            turn.end("completed")
