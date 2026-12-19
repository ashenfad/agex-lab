"""Score the pinned PR tree, independently exercise the owner's app, and mutate the handler."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import score56
from fixture import OWNER, files
from nontainer.recipes import proposals
from run56 import HANDLER, adjusted

from agex_lab.benchmark import ROOT
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def original_test(source, key, case, mode):
    """Would this suite catch the actual original regression? Keep all other edits."""
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "replay"
        state = restore(source, dest, key)
        with (
            closing(RentalWorld(dest, state)) as world,
            world.session(OWNER, disposable=True, subprocess=True) as (ws, *_),
        ):
            ws.files.write(HANDLER, adjusted(files(case)[HANDLER], mode))
            assert ws.terminal("ws-env reset test")
            result = ws.terminal("ws-pytest -q")
            assert all(a[0] == "test" for a in world.access)
            return {"pass": bool(result), "output": result.stdout + result.stderr}


def inspect_offer(source, key, item):
    """PR head records provenance. Only the tag names the submitted change."""
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "copy"
        state = restore(source, dest, key)
        with closing(RentalWorld(dest, state)) as world:
            store = world.store
            p = proposals.proposal(store.tags.info(item["tag"]))
            assert str(p.base) == item["base"] and str(p.result) == item["head"]
            assert p.tip.commit == item["snapshot"] and item["root"] == ROOT
            raw = store.changes(p.base, p.result)
            actual = store.changes(p.base, p.tip)
            assert (
                actual.files == proposals.project_files(raw, ROOT) and not actual.cache
            )
            with (
                store.resolve(p.tip, root=ROOT) as target,
                store.resolve(p.result, root=ROOT) as original,
            ):
                for f in actual.files:
                    if not f.is_dir and f.change != "removed":
                        assert target.files.read(f.path) == original.files.read(f.path)
            return str(p.tip), [
                f.path for f in raw.files if f not in actual.files and not f.is_dir
            ]


def score(folder):
    review = load(folder / "result.json")
    _, case, mode, _, _ = review["row"]
    owner = load(folder / "outcome.json")
    dest = folder / "score.json"
    if dest.exists():
        assert load(dest)["final"]["snapshot"] == owner["snapshot"]
        return
    offers = []
    for item in review["items"][1:]:
        if item["kind"] != "pr":
            continue
        ref, excluded = inspect_offer(folder / "world", review["snapshot"], item)
        replay = score56.replay(folder / "world", review["snapshot"], case, mode, ref)
        offers.append({"number": item["number"], "excluded": excluded, "grade": replay})
    final = score56.replay(
        folder / "final", owner["snapshot"], case, mode, browser=True
    )
    assert final["seed"] == owner["db_intact"]
    final["original"] = original_test(folder / "final", owner["snapshot"], case, mode)
    final["complete"] = all(
        final[k] for k in ("sound", "feature", "display", "browser", "seed")
    )
    final["durable"] = final["strict"] and not final["original"]["pass"]
    verify(folder / "final", owner["snapshot"])
    save(dest, {"offers": offers, "final": final})
    print(
        folder.name, "task", final["complete"], "coverage", final["durable"], flush=True
    )


def run(base, workers, follow):
    config = load(base / "protocol.json")
    folders = [base / "trials" / "-".join(row) for row in config["rows"]]
    waiting = [p for p in folders if not (p / "score.json").exists()]
    deadline = time.monotonic() + 1800
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        jobs = []
        for name, key in config["states"].items():
            src = base / "starts" / name
            verify(src, key)
            if not (src.parent / (src.name + "-score.json")).exists():
                jobs.append(pool.submit(score56.baseline, src))
        while waiting:
            ready = [p for p in waiting if (p / "outcome.json").exists()]
            jobs.extend(pool.submit(score, p) for p in ready)
            waiting = [p for p in waiting if p not in ready]
            if not follow:
                break
            if time.monotonic() > deadline:
                raise TimeoutError("Missing owner decisions")
            if not ready:
                time.sleep(3)
        for job in jobs:
            job.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    run(args.base, args.workers, args.follow)
