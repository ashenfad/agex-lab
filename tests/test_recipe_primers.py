"""Exercise rendered role instructions without a model key or archived traces."""

import importlib
from contextlib import closing
from pathlib import Path

import pytest
from agex import Agent
from agex.providers.scripted import ScriptedProvider
from nontainer.adapters.tools import Toolset
from nontainer.conformance.corpus import says

from agex_lab.benchmark import ROOT
from agex_lab.worlds.rental.world import RentalWorld, initial


@pytest.fixture
def guidance():
    recipes = pytest.importorskip("nontainer.recipes")
    if not hasattr(recipes, "compose"):
        pytest.skip("Needs the recipe primer SDK branch")
    from agex_lab.worlds.rental import maintenance

    return maintenance


@pytest.mark.parametrize("mode", ["baseline", "maintain", "request"])
def test_owner_matches_round54(monkeypatch, tmp_path, guidance, mode):
    from nontainer.recipes import Forge, compose

    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round53", "round54"):
        monkeypatch.syspath_prepend(str(root / folder))
    study = importlib.import_module("run54")
    with closing(RentalWorld(tmp_path, initial())) as world:
        world.register(study.OWNER, "Music school")
        forge = Forge(world.store, sessions=[study.OWNER])
        with world.store.open(study.OWNER, root=ROOT):
            pass
        with study.prior.application(world, study.OWNER, forge) as bundle:
            ws, tools, base, _ = bundle
            if mode == "request":
                study.register(ws, [])
            text = guidance.owner_primer(
                compose(base, study.COMMON),
                forge,
                override="" if mode == "baseline" else None,
                release=study.SUGGEST if mode == "request" else None,
            )
            assert text == base + "\n" + study.guidance(mode)
            agent = Agent(ScriptedProvider([says("OK")]), primer=text)
            with closing(agent.session(ws, toolset=tools)) as session:
                system = session._system().text
                assert system.count("- forge:") == 1
                assert system.count(study.Commons.primer) == 1
                assert system.count(forge.maintainer_primer) == (mode != "baseline")
                assert forge.reviewer_primer not in system
                assert ("ws-studio publish" in system) == (
                    "ws-studio" in ws.runtime.commands
                )


def test_reviewer_keeps_the_assignment_separate(tmp_path, guidance):
    from nontainer.recipes import Forge

    with closing(RentalWorld(tmp_path, initial())) as world:
        forge = Forge(world.store, sessions=["desk", "night-owl"])
        brief = "Report one issue. Do not prepare a patch."
        primer = guidance.reviewer_primer(forge, "desk", brief)
        assert primer.count(forge.reviewer_primer) == 1
        assert "ws-env run --from desk ws-pytest -q" in primer
        assert primer.endswith(brief)
        assert forge.maintainer_primer not in primer
        control = guidance.reviewer_primer(forge, "desk", brief, override="")
        assert primer == forge.reviewer_primer + "\n" + control
        with world.store.open("night-owl", mounts=forge.skill_mounts()) as ws:
            forge.register(ws)
            agent = Agent(ScriptedProvider([says("OK")]), primer=primer)
            with closing(agent.session(ws, toolset=Toolset(ws))) as session:
                text = session._system().text
                assert text.count(primer) == text.count("- forge:") == 1
                assert forge.maintainer_primer not in text
                assert "ws-studio" not in text
