"""Capabilities used only by historical trials."""

from contextlib import closing
from importlib.metadata import version

import pytest


@pytest.fixture(scope="session")
def prompted_notes():
    """Round 17/18 used an editable agex with the same version as PyPI 0.18.0."""
    if version("agex") != "0.18.0":
        return True
    from agex import Agent
    from agex.providers.scripted import ScriptedProvider
    from nontainer import Store
    from nontainer.conformance.corpus import says

    with (
        Store(memory=True) as store,
        store.open("probe") as ws,
        closing(Agent(ScriptedProvider([says("ok")])).session(ws)) as session,
    ):
        session.inbox.put("change", kind="event", label="probe", hold=True)
        assert session.say("prompt").status == "completed"
        return "event from probe" in session.runs[-1].messages[0].text
