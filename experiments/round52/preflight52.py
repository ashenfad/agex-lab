"""Compare disposable test results with the original Round 51 grades offline."""

import argparse
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from grade import role_for
from nontainer.commons import Commons
from nontainer.wsgit import register_wsgit
from run52 import REVIEWER, coordinator, previous

from agex_lab.benchmark import ROOT
from agex_lab.pilot import load
from agex_lab.worlds.rental.scenario import OWNERS
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def check(parent, sid, passed):
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "work"
        key = verify(parent)
        state = restore(parent, dest, key)
        before = deepcopy(state["databases"])
        with (
            closing(RentalWorld(dest, state)) as world,
            closing(
                Commons(
                    world.store,
                    root=ROOT,
                    viewer=sid,
                    sessions=list(state["directory"]),
                )
            ) as view,
            world.store.open(REVIEWER, root=ROOT) as reviewer,
        ):
            register_wsgit(reviewer)
            result = {"executions": [], "checks": []}
            forge = coordinator(world, sid, view, result)
            forge.register(reviewer)
            assert reviewer.terminal(f"ws-git worktree add project {sid}")
            heads = world.store.provider.heads()
            cmd = f"ws-env run --from {sid}"
            test = reviewer.terminal(f"{cmd} ws-pytest -q")
            assert (
                bool(test) == passed
                and ("passed" if passed else "AssertionError") in test.stdout
            ), test
            assert not reviewer.terminal("ws-env run --from .forge ls")
            output = reviewer.terminal(
                f"""{cmd} --copy-live python -c 'from host import db; print(len(db.rows())); db.put({{"id":"temp"}})'"""
            )
            assert output and int(output.stdout) == len(before[sid]), output
            clean = reviewer.terminal(
                f"""{cmd} python -c 'from host import db; print(len(db.rows()))'"""
            )
            assert clean and clean.stdout.strip() == "0", clean
            assert before == state["databases"]
            assert heads == world.store.provider.heads()
            print(parent, test.exit_code, test.stdout.strip().splitlines()[-1])
        verify(parent, key)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path)
    root = p.parse_args().baseline
    for model, case, arm in previous.matrix():
        if arm == "control":
            folder = root / model / case
            passed = load(folder / "initial_tests.json")["code"] == 0
            assert passed == (case == "healthy")
            check(folder / "start", OWNERS[role_for(case)][0], passed)
