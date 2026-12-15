"""Explicit integration check for the post-Round 33 SDK. Run by path."""

from contextlib import closing

from agex import Agent
from agex.providers.scripted import ScriptedProvider
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.commons import Commons
from nontainer.conformance.corpus import says

from agex_lab.curator import HOME, MEMORY, provision


def test_clipped_shared_watch():
    content = "Checked stock.\n" * 250 + "Final count 42.\n"
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        provision(store)
        with store.open(HOME) as owner:
            owner.files.write(MEMORY, content)
        view = Commons(store, sessions=[HOME, "reader"], viewer="reader")
        with closing(view), store.open("reader", mounts=view.mounts) as ws:
            view.register(ws)
            assert ws.terminal(
                "ws-watch add --mode additions /commons/memory/MEMORY.md"
            )
            provider = ScriptedProvider([says("Ready.")])
            with closing(Agent(provider).session(ws)) as reader:
                assert reader.say("Check for changes.").status == "completed"
                notice = next(
                    m.text for m in reader.runs[-1].messages if m.role == "user"
                )
                command = f"ws-watch read {HOME}:{MEMORY}"
                assert f"[truncated, run: {command}]" in notice
                assert "Final count" not in notice
                result = ws.terminal(command)
                assert result and result.stdout == content
