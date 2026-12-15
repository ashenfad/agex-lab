"""Offline end-to-end checks for the editable curator SDK branches."""

import json
from contextlib import closing

import pytest
from agex import Agent
from agex.providers.scripted import ScriptedProvider
from agex.record import Run, dump_run
from agex.traces import AgexTraces
from nontainer import Store, conversation
from nontainer.adapters import wssessions
from nontainer.commons import Commons
from nontainer.conformance.corpus import calls, fails, says, writes
from nontainer.wake import Idle, Wake

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab.curator import COMMAND, HOME, MEMORY, Curator, provision


def work(store, name, message):
    agent = Agent(ScriptedProvider([says("Recorded.")]))
    with store.open(name) as ws, closing(agent.session(ws)) as session:
        outcome = session.say(message)
        assert outcome.status == "completed"
        return ws.ref


def tick(curator):
    _, schedules, errors = curator.store.schedules(HOME)
    assert not errors
    spec = schedules["review"]
    assert spec.command == COMMAND and not spec.can_write
    with closing(curator.clock()) as clock:
        recent = clock.registry.fires(HOME, "review", 1)
        previous = recent[0].due if recent else spec.since
        clock.tick(now=previous)
        (future,) = clock.tick(now=spec.next_after(previous))
        result = future.result(timeout=15)
        assert result.state == "ok", result
        return result.wake


def cursors(store):
    with store.open(HOME, create=False) as ws:
        return json.loads(ws.files.read("cursors.json"))


def review(ref, since=None, *, publish=False, run="001"):
    mount = "ws-git worktree add --trace"
    if since:
        mount += f" --since {since}"
    mount += f" review/planner {ref}"
    steps = [
        calls(
            "terminal",
            command=f"cat {MEMORY} && {mount} && cat review/planner/.trace/index.md",
        ),
        calls("terminal", command=f"cat review/planner/.trace/runs/{run}-*/run.md"),
    ]
    if publish:
        steps.append(writes(MEMORY, f"# Shared memory\nUse UTC ({ref}, run 001).\n"))
    steps.append(says('["planner"]'))
    return ScriptedProvider(steps)


def test_incremental_memory(tmp_path, monkeypatch):
    monkeypatch.delenv("NONTAINER_KV", raising=False)
    with Store(tmp_path, traces={"agex": AgexTraces()}) as store:
        assert provision(store).session == ".memory"
        with pytest.raises(ValueError, match="already exists"):
            provision(store)
        curator = Curator(store, [HOME, "planner", "planner.helper"])
        curator.registry.mark_delegate("planner.helper")
        work(store, "planner.helper", "Delegate only")
        work(store, "private", "Outside scope")
        with store.open("planner") as ws:
            ws.files.write("draft", "No conversation yet")
        assert not tick(curator)
        assert curator.review(pytest.fail) == []
        first = work(store, "planner", "Use UTC")
        assert tick(curator)
        assert not cursors(store)
        provider = review(first, publish=True)

        def make_provider(model):
            assert model == "openai-responses:gpt-6-luna"
            return provider

        assert curator.review(make_provider) == ["planner"]
        assert cursors(store)["planner"]["head"] == first.commit
        assert "Use UTC" in str(provider.seen[2])
        assert not store.inbox(HOME).pending()

    with Store(tmp_path, traces={"agex": AgexTraces()}) as store:
        curator = Curator(store, [HOME, "planner"])
        with store.open("planner") as ws:
            ws.files.write("draft", "Only a file changed")
        assert not tick(curator)
        second = work(store, "planner", "No new decision")
        assert tick(curator)
        provider = review(second, since=first, run="002")
        assert curator.review(lambda _: provider) == ["planner"]
        assert f"--since {first}" in str(provider.seen[0])
        assert "+ 002-" in str(provider.seen[1])
        assert "No new decision" in str(provider.seen[2])
        assert not tick(curator)


def test_receipts_and_racing_turn():
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        provision(store)
        curator = Curator(store, ["planner", "other"])
        first = work(store, "planner", "Use UTC")
        work(store, "other", "Another project")
        assert tick(curator)
        with pytest.raises(RuntimeError):
            curator.review(lambda _: ScriptedProvider([fails("error")]))
        assert not cursors(store)
        assert tick(curator)
        with pytest.raises(ValueError, match="host cursors"):
            curator.review(
                lambda _: ScriptedProvider(
                    [writes("cursors.json", '{"planner": {}}'), fails("error")]
                )
            )
        assert not cursors(store)
        assert tick(curator)
        with pytest.raises(ValueError, match="Unverified review"):
            curator.review(lambda _: ScriptedProvider([says('["planner"]')]))
        assert not cursors(store)
        assert tick(curator)

        def racing_provider(model):
            work(store, "planner", "A concurrent turn")
            return review(first)

        assert curator.review(racing_provider) == ["planner"]
        saved = cursors(store)
        assert list(saved) == ["planner"]
        assert saved["planner"]["head"] == first.commit
        assert tick(Curator(store, ["planner"]))
        # Revocation after a fire discards its obsolete invitation.
        assert Curator(store, []).review(pytest.fail) == []
        assert not store.inbox(HOME).pending()


def test_consumer_opts_in():
    pytest.importorskip("nontainer.wswatch")
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        provision(store)
        curator = Curator(store, ["planner"])
        view = Commons(store, sessions=[HOME, "reader"], viewer="reader")
        with closing(view), store.open("reader", mounts=view.mounts) as ws:
            view.register(ws)

            provider = ScriptedProvider([says("Ready.") for _ in range(5)])
            with closing(Agent(provider).session(ws)) as reader:

                def opening():
                    assert isinstance(Wake().next(ws.inbox()), Idle)
                    assert reader.say("Check for changes.").status == "completed"
                    return next(
                        m.text for m in reader.runs[-1].messages if m.role == "user"
                    )

                assert "ws-watch" not in opening()
                assert ws.terminal("ws-watch add /commons/memory/MEMORY.md")
                assert f"{HOME}:{MEMORY}" in ws.files.read("ws-watch.toml").decode()
                assert "# Shared memory" in opening()
                assert "ws-watch" not in opening()
                first = work(store, "planner", "Use UTC")
                assert tick(curator)
                assert curator.review(lambda _: review(first, publish=True)) == [
                    "planner"
                ]
                assert f"+Use UTC ({first}, run 001)." in opening()
                assert "ws-watch" not in opening()


@pytest.mark.parametrize("resume", [True, False])
def test_checkpoint(resume):
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        provision(store)
        curator = Curator(store, ["planner"])

        def record(ids, status):
            with store.open("planner", autocommit=False) as ws:
                run = Run(run_id=ids[-1], status=status)
                conversation.write(
                    ws.provider.kv,
                    conversation.Index("agex", ws.session, ids),
                    runs={run.run_id: dump_run(run)},
                )
                ws.commit({"tool": "turn", "runs": {run.run_id: status}})
                return ws.ref

        record(("draft",), None)
        assert tick(curator)
        assert curator.review(pytest.fail) == []
        assert not cursors(store)
        assert not tick(curator)
        # Either the same run finishes or the user abandons it for a new one.
        ids = ("draft",) if resume else ("draft", "next")
        final = record(ids, "completed")
        assert tick(curator)
        assert curator.review(lambda _: review(final, run=f"{len(ids):03}")) == [
            "planner"
        ]
        assert cursors(store)["planner"]["head"] == final.commit
        assert not tick(curator)
