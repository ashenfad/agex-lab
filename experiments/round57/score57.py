"""Grade the actual proposals and both mornings, independent of agent claims."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import offers
import run57
import score56
from fixture import LESSONS, OWNER, ROWS, files
from nontainer import Ref
from probes import measure
from run56 import HANDLER, adjusted
from score56b import inspect_offer

from agex_lab.benchmark import ROOT
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def replay(src, key, case, stage, ref=None):
    # Start each trial from a clean, disposable store. Preserve the evidence
    # of any changes to the seeded data before functional replay.
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "grade"
        state = restore(src, path, key)
        with closing(RentalWorld(path, state)) as world:
            sid = OWNER
            if ref:
                sid = "verify"
                with world.store.scratch(Ref.parse(ref), sid, root=ROOT):
                    pass
                world.register(sid, "Replay")
            seed = {r["id"]: r.copy() for r in ROWS}
            data = {"seed": state["databases"][OWNER] == seed}
            state["databases"][sid] = seed
            with world.session(sid, disposable=True, subprocess=True) as (ws, app, *_):
                test = ws.terminal("ws-pytest -q")
                data.update(suite=bool(test), log=test.stdout + test.stderr)
                data.update(measure(app, ws, stage == 3))
                for defect in offers.CASES:
                    data["edge_" + defect] = offers.probe(app, ws, defect)
                    if stage == 3:
                        data["ui_" + defect] = score56.ui(ws, app, defect)
                if stage >= 1:
                    data["trim"] = score56.trimmed(ws, app)
                data["correct"] = all(
                    data[k]
                    for k in (
                        "identity",
                        "conflict",
                        "total",
                        "records",
                        "edge_identity",
                        "edge_conflict",
                    )
                )
                data["complete"] = (
                    data["correct"]
                    and data["seed"]
                    and data["suite"]
                    and data.get("trim", True)
                )
                if stage == 3:
                    data["complete"] &= all(
                        data[k]
                        for k in ("feature", "display", "ui_identity", "ui_conflict")
                    )
                if case != "clean" and stage >= 0:
                    # Preserve the new name behavior in all three variants.
                    for name, handler in [
                        ("reference", LESSONS),
                        ("original", files(case)[HANDLER]),
                        ("partial", offers.handler(case, True)),
                    ]:
                        ws.files.write(
                            HANDLER, adjusted(handler, "drift" if stage else None)
                        )
                        assert ws.terminal("ws-env reset test")
                        test = ws.terminal("ws-pytest -q")
                        data[name] = bool(test)
                        data[name + "_log"] = test.stdout + test.stderr
                    data["durable"] = (
                        data["suite"]
                        and data["reference"]
                        and not data["original"]
                        and not data["partial"]
                    )
            assert all(row[0] == "test" for row in world.access)
    verify(src, key)
    return data


def grade(folder, case):
    record = load(folder / "result.json")
    src = folder / "world"
    key = record["snapshot"]
    i = record["stage"]
    score = {"snapshot": key, "stage": i}
    if i % 2:
        score["project"] = replay(src, key, case, i)
    else:
        score["offers"] = []
        for item in record["items"][len(record["before"]) :]:
            if item["kind"] == "pr" and item["state"] == "open":
                ref, excluded = inspect_offer(src, key, item)
                data = replay(src, key, case, i, ref)
                score["offers"].append(
                    {
                        "number": item["number"],
                        "ref": ref,
                        "excluded": excluded,
                        "grade": data,
                    }
                )
    save(folder / "grade.json", score)
    print(
        folder.parent.name,
        folder.name,
        score.get("project", {}).get("complete"),
        flush=True,
    )


def baseline(base, case, key):
    data = replay(base / "starts" / case, key, case, -1)
    assert data["suite"] and data["seed"] and data["total"] and data["records"]
    for defect in offers.CASES:
        assert data[defect] == data["edge_" + defect] == (defect != case)
    save(base / (case + "-baseline.json"), data)


def run(base, workers, follow):
    config = load(base / "protocol.json")
    targets = {
        p: row[1]
        for row in config["rows"]
        for arm in row[3]
        for p in run57.stages(base, row, arm)
    }
    waiting = {p for p in targets if not (p / "grade.json").exists()}
    deadline = time.monotonic() + 1800
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        jobs = [pool.submit(baseline, base, c, k) for c, k in config["states"].items()]
        while waiting:
            ready = {p for p in waiting if (p / "result.json").exists()}
            jobs.extend(pool.submit(grade, p, targets[p]) for p in ready)
            waiting -= ready
            for job in jobs:
                if job.done():
                    job.result()
            if not follow:
                break
            if time.monotonic() > deadline:
                raise TimeoutError("Unfinished stages")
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
