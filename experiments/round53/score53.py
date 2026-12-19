"""Score closed owner worlds and exact offers in independent disposable copies."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

from fixture import OWNER, files
from nontainer import Ref
from probes import grade, measure

from agex_lab.benchmark import ROOT
from agex_lab.interfaces import digest
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def regression(ws, case):
    """Can this suite distinguish the original faulty handler from the clean one?"""
    outcomes = {}
    for variant in ("clean", case):
        path = "app/api/lessons.py"
        ws.files.write(path, files(variant)[path])
        assert ws.terminal("ws-env reset test")
        test = ws.terminal("ws-pytest -q")
        outcomes[variant] = {"pass": bool(test), "output": test.stdout + test.stderr}
    return outcomes


def replay(folder, result, offer=None):
    start = folder.parents[2] / "starts" / result["case"]
    verify(start, result["parent"])
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "work"
        restore(folder / "world", dest, result["snapshot"])
        state = load(start / "state.json")
        original = deepcopy(state["databases"])
        with closing(RentalWorld(dest, state)) as world:
            sid = OWNER
            score = {}
            if offer:
                tip = Ref.parse(offer["head"])
                base = Ref.parse(offer["base"])
                assert base.session == OWNER
                changes = world.store.changes(base, tip)
                assert not changes.cache
                score["paths"] = [f.path for f in changes.files]
                score["head"] = str(tip)
                sid = "replay"
                with world.store.scratch(tip, sid, root=ROOT) as scratch:
                    assert not world.store.changes(scratch.ref, tip).files
                world.register(sid, "Submitted proposal")
                state["databases"][sid] = deepcopy(original[OWNER])
            with world.session(sid) as (ws, app, *_):
                if offer:
                    suite = ws.terminal("ws-pytest -q")
                    score.update(suite=bool(suite), output=suite.stdout + suite.stderr)
                    score.update(measure(app, ws, False))
                if result["case"] in ("identity", "conflict"):
                    score["regression"] = regression(ws, result["case"])
            assert state["databases"][sid] == original[OWNER] and not any(
                row[0] != "test" for row in world.access
            )
            return score


def score(path):
    folder = path.parent
    result = load(path)
    verify(folder / "world", result["snapshot"])
    final = grade(folder / "world", browser=True)
    if result["case"] in ("identity", "conflict"):
        final.update(replay(folder, result))
    for offer in result["offered"]:
        if offer["kind"] == "pr":
            save(
                folder / f"offer-{offer['number']}.json", replay(folder, result, offer)
            )
    verify(folder / "world", result["snapshot"])
    final.update(
        snapshot=result["snapshot"], scorer=digest(Path(__file__).read_bytes())
    )
    save(folder / "evaluation.json", final)
    print(folder, [k for k, v in final.items() if v is False], flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    key = digest(Path(__file__).read_bytes())
    paths = [
        f
        for f in sorted(args.base.glob("*/*/*/result.json"))
        if not (f.parent / "evaluation.json").exists()
        or load(f.parent / "evaluation.json").get("scorer") != key
    ]
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn")) as pool:
        list(pool.map(score, paths))


if __name__ == "__main__":
    main()
