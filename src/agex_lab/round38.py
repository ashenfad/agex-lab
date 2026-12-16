"""Repeat Round 37 with the full SDK Commons primer."""

import shutil
from dataclasses import replace

from agex.traces import AgexTraces
from nontainer import Store
from nontainer.wsgit import register_wsgit

from . import round36, round37
from .ergonomics import sdk
from .pilot import load
from .round31 import READERS
from .round35_world import RULE
from .round36_world import STATES, index_run, ruling

STUDY = replace(round37.STUDY, number=38)


def design():
    return round36.design(STUDY)


def copy_sources(previous, base):
    """Reuse only the four synthetic source stores. Readers always start fresh."""
    manifest = load(previous / "manifest.json")
    if (
        manifest["sdk"] != sdk()
        or manifest["models"] != READERS
        or list(map(tuple, manifest["order"])) != round37.design()
    ):
        raise ValueError("Expected matching Round 37 sources")
    sources = manifest["sources"]
    for block, position in enumerate(STUDY.bulletin_positions, 1):
        for state in STATES:
            refs = sources[str(block)][state]
            name = f"seed-{state}{block}"
            shutil.copytree(previous / name, base / name)
            with (
                Store(base / name, traces={"agex": AgexTraces()}) as store,
                store.open("reader") as ws,
            ):
                register_wsgit(ws)
                latest = index_run(ws, "cedar", position)
                original = index_run(ws, "cedar", 2)
                if (
                    store.repo.branches.get("cedar") != refs["head"]
                    or latest != refs["latest"]
                    or not refs["pin"].endswith(original.split(":", 1)[1])
                    or RULE not in ws.terminal("ws-git show " + original).stdout
                    or ruling(state, block)
                    not in ws.terminal("ws-git show " + latest).stdout
                ):
                    raise ValueError(f"Unexpected source in {name}")
    return sources


if __name__ == "__main__":
    round36.main(STUDY, copy_sources=copy_sources)
