"""Offline checks for Studio metadata and discovery during scheduled reviews."""

import asyncio
import json
from contextlib import closing

import pytest
from agex import Agent
from agex.providers.scripted import ScriptedProvider
from agex.traces import AgexTraces
from nontainer import Store
from nontainer.adapters import wssessions
from nontainer.conformance.corpus import calls, says

if not hasattr(wssessions, "scheduled_directory"):
    pytest.skip("Needs the editable session directory SDK", allow_module_level=True)

from agex_lab.curator import HOME, provision
from agex_lab.round28_catalog import CatalogCurator, summarize


def test_summary():
    previous = {"title": "Old café", "description": None}
    provider = ScriptedProvider(
        [
            says(
                json.dumps({"title": "  A  B\n" + "x" * 90, "description": "z" * 350})
            ),
            says('{"title":"Lunch","description":null}'),
        ]
    )
    result = asyncio.run(summarize(previous, "old" * 2100 + "\nnew", provider))
    assert result == {"title": "A B " + "x" * 56, "description": "z" * 300}
    assert "Old café" in str(provider.seen[0])
    assert "new" in str(provider.seen[0]) and "oldold" not in str(provider.seen[0])
    assert asyncio.run(summarize(None, "private", provider)) == {
        "title": "Lunch",
        "description": None,
    }


@pytest.mark.parametrize(
    "answer",
    [
        "bad",
        "[]",
        '{"title":"X"}',
        '{"title":" ","description":null}',
        '{"title":"X","description":1}',
    ],
)
def test_invalid_summary(answer):
    with pytest.raises(ValueError):
        asyncio.run(summarize(None, "data", ScriptedProvider([says(answer)])))


def test_review_discovery():
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        provision(store)
        profiles = {
            "planner": {"title": "Events", "description": "Tracks holidays"},
            "helper": {"title": "Delegate", "description": None},
        }
        curator = CatalogCurator(store, profiles, model="offline")
        curator.registry.mark_delegate("helper")
        for name in profiles:
            agent = Agent(ScriptedProvider([says("Done")]))
            with store.open(name) as ws, closing(agent.session(ws)) as session:
                ws.files.write(f"shared/{name}/ABOUT.md", f"Offering from {name}")
                assert session.say("Record").status == "completed"
                ref = ws.ref
                if name == "planner":
                    planner = ref

        spec = store.schedules(HOME)[1]["review"]
        with closing(curator.clock()) as clock:
            clock.tick(now=spec.since)
            (future,) = clock.tick(now=spec.next_after(spec.since))
            assert future.result(timeout=15).wake
        provider = ScriptedProvider(
            [
                calls("terminal", command="ws-sessions directory"),
                calls("terminal", command="ws-commons ls"),
                calls(
                    "terminal",
                    command=f"ws-git worktree add --trace review/planner {planner}",
                ),
                says('["planner"]'),
            ]
        )
        assert curator.review(lambda _: provider) == ["planner"]
        assert "Tracks holidays" in str(provider.seen[1])
        assert "Events" in str(provider.seen[1])
        assert "Offering from planner" in str(provider.seen[2])
        assert "Offering from helper" not in str(provider.seen[2])
        assert "Delegate" not in str(provider.seen[1])
