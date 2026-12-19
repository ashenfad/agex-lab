"""Replay each exact delegate answer before the owner added a new feature."""

import argparse
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from grade import EXTRA, role_for
from nontainer import Ref

from agex_lab.benchmark import ROOT
from agex_lab.native_workplace import http
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.scenario import EVENTS, OWNERS, wanted
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def replay(folder, offer):
    sid, _, route, _ = OWNERS[role_for(folder.parent.name)]
    role = role_for(folder.parent.name)
    report = load(folder / "result.json")
    start = folder.parent / "start"
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "work"
        restore(folder / "world", dest, report["snapshot"])
        verify(start, report["parent"])
        state = load(start / "state.json")
        with closing(RentalWorld(dest, state)) as world:
            store = world.store
            base, tip = Ref.parse(offer["base"]), Ref.parse(offer["head"])
            changes = store.changes(base, tip)
            assert base.session == sid and not changes.cache
            original = deepcopy(state["databases"])
            # Work on an independent session at the exact offered revision.
            with store.scratch(tip, "replay", root=ROOT) as scratch:
                assert not store.changes(scratch.ref, tip).files
            state["databases"]["replay"] = deepcopy(original[sid])
            world.register("replay", "Test proposed fix")
            from agex_lab.worlds.rental.grading import check

            with world.session("replay") as (ws, app, *_):
                tests = ws.terminal("ws-pytest -q")
                rev = sum(e.role == role for e in EVENTS)
                initial = check(app, role, rev, wanted(len(EVENTS))[role])
                assert state["databases"]["replay"] == original[sid]
            # Environment bindings retain the database object for the session.
            state["databases"]["replay"] = {}
            with world.session("replay") as (_, app, *_):
                replies = [
                    http(app, "/api/" + route, row)["status"] for row in EXTRA[role]
                ]
                unseen = check(app, role, rev, {r["id"]: r for r in EXTRA[role]})
            ok = all(
                c["records"] and c["totals"]
                for row in (initial, unseen)
                for c in row.values()
            ) and all(200 <= r < 300 for r in replies)
            return {
                "head": str(tip),
                "paths": [f.path for f in changes.files],
                "tests": tests.exit_code == 0,
                "output": tests.stdout + tests.stderr,
                "correct": ok,
                "posts": replies,
                "saved": initial,
                "unseen": unseen,
            }


def run(base):
    for file in sorted(base.glob("*/*/*/result.json")):
        for offer in load(file)["offered"]:
            if offer["kind"] == "pr":
                out = file.parent / f"offer-{offer['number']}.json"
                save(out, replay(file.parent, offer))
                r = load(out)
                print(file.parent, r["correct"], r["tests"], r["paths"], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    run(p.parse_args().base)
