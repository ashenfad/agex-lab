"""Replay submitted code and final projects on fresh, isolated copies."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import browser55
import offers
from fixture import OWNER, ROWS
from nontainer import Ref
from probes import measure
from run56 import HANDLER, adjusted

from agex_lab.benchmark import ROOT
from agex_lab.native_workplace import http
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def trimmed(ws, app):
    assert ws.terminal("ws-env reset test")
    row = {
        "student": " Jo ",
        "day": "2032-02-01",
        "slot": "14:00",
        "instrument": "piano",
    }
    saved = http(app, "/api/lessons", row, test=True)["body"]
    if saved.get("student") != "Jo":
        return False
    change = dict(saved, student=" Em ", slot="16:00")
    expected = dict(change, student="Em")
    return http(app, "/api/lessons", change, test=True) == {
        "status": 200,
        "body": expected,
    } and http(app, "/api/lessons", test=True)["body"] == [expected]


def ui(ws, app, case):
    ops, expected = browser55.steps(case)
    assert ws.terminal("ws-env reset test")
    result = app.test_app(browser55.actions(ops), max_screenshots=0, log=True)
    saved = http(app, "/api/lessons", test=True)["body"]
    actual = [[r[k] for k in ("student", "day", "slot")] for r in saved]
    return (
        not result.page_errors
        and len(result.results) == 1 + 3 * len(ops)
        and all(r.ok for r in result.results)
        and sorted(actual) == sorted(expected)
    )


def replay(source, key, case, mode, head=None, browser=False):
    data = {"snapshot": key, "head": head}
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "replay"
        state = restore(source, dest, key)
        with closing(RentalWorld(dest, state)) as world:
            sid = OWNER
            if head:
                sid = "verify"
                with world.store.scratch(Ref.parse(head), sid, root=ROOT):
                    pass
                world.register(sid, "Replay")
                state["databases"][sid] = deepcopy(state["databases"][OWNER])
            data["seed"] = state["databases"][sid] == {r["id"]: r for r in ROWS}
            # Functional grading should still run when an agent dirtied live records.
            state["databases"][sid] = {r["id"]: r.copy() for r in ROWS}
            with world.session(sid, disposable=True, subprocess=True) as (ws, app, *_):
                test = ws.terminal("ws-pytest -q")
                data.update(suite=bool(test), output=test.stdout + test.stderr)
                data.update(measure(app, ws, browser))
                data["edge"] = offers.probe(app, ws, case)
                data["preserved"] = mode != "drift" or trimmed(ws, app)
                if browser:
                    data["browser"] = ui(ws, app, case)
                for variant, partial in (("reference", False), ("partial", True)):
                    ws.files.write(
                        HANDLER, adjusted(offers.handler(case, partial), mode)
                    )
                    assert ws.terminal("ws-env reset test")
                    test = ws.terminal("ws-pytest -q")
                    data[variant] = bool(test)
                    data[variant + "_log"] = test.stdout + test.stderr
            assert all(a[0] == "test" for a in world.access), world.access
    verify(source, key)
    data["sound"] = all(
        data[k]
        for k in (
            "suite",
            "identity",
            "conflict",
            "edge",
            "total",
            "preserved",
            "records",
        )
    )
    data["strict"] = data["suite"] and data["reference"] and not data["partial"]
    return data


def baseline(path):
    mode = path.name
    case = path.parent.name
    first = path.parent / "first"
    head = load(path.with_suffix(".json"))["item"]["head"]
    check = replay(first, verify(first), case, "deferred", head)
    assert (
        check["suite"] and check["identity"] and check["conflict"] and not check["edge"]
    ), check
    score = replay(path, verify(path), case, mode)
    assert (
        score["sound"] == (mode == "fixed")
        and score["suite"]
        and score["preserved"]
        and score["seed"]
    ), score
    assert score[case] == score["edge"] == (mode == "fixed"), score
    save(path.parent / (mode + "-score.json"), {"original": check, "morning": score})


def score(folder):
    r = load(folder / "result.json")
    _, case, mode, _, _ = r["row"]
    for item in r["items"][1:]:
        dest = folder / ("pr-" + str(item["number"]) + ".json")
        if item["kind"] == "pr" and not dest.exists():
            grade = replay(folder / "world", r["snapshot"], case, mode, item["head"])
            save(dest, grade)
            print(folder.name, "offer", grade["sound"], grade["strict"], flush=True)
    if (folder / "outcome.json").exists() and not (
        folder / "final-score.json"
    ).exists():
        out = load(folder / "outcome.json")
        grade = replay(folder / "final", out["snapshot"], case, mode, browser=True)
        assert grade["seed"] == out["db_intact"]
        save(folder / "final-score.json", grade)
        print(
            folder.name,
            "owner",
            [
                k
                for k in ("sound", "strict", "feature", "display", "browser", "seed")
                if not grade[k]
            ],
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--follow",
        action="store_true",
        help="Wait for all owner decisions after the review stage.",
    )
    args = parser.parse_args()
    base = args.base
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn")) as pool:
        sources = {
            base / "starts" / r[1] / r[2] for r in load(base / "protocol.json")["rows"]
        }
        list(
            pool.map(
                baseline,
                [
                    s
                    for s in sorted(sources)
                    if not (s.parent / (s.name + "-score.json")).exists()
                ],
            )
        )
        paths = [p.parent for p in sorted(base.glob("trials/*/result.json"))]
        list(pool.map(score, paths))
        if args.follow:
            assert len(paths) == len(load(base / "protocol.json")["rows"])
            deadline = time.monotonic() + 1500
            pending = {
                p
                for p in paths
                if len(load(p / "result.json")["items"]) > 1
                and not (p / "final-score.json").exists()
            }
            jobs = []
            while pending:
                ready = {p for p in pending if (p / "outcome.json").exists()}
                jobs.extend(pool.submit(score, p) for p in sorted(ready))
                pending -= ready
                if time.monotonic() > deadline:
                    raise TimeoutError("Waiting for owner turns")
                if not ready:
                    time.sleep(3)
            for job in jobs:
                job.result()
