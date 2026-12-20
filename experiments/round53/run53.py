"""Matched desk maintenance study. Requires PYTHONPATH=experiments/round51."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing, nullcontext
from copy import deepcopy
from multiprocessing import get_context
from pathlib import Path

import run as prior
from fixture import ARMS, CASES, NEXT, OWNER, SPEC, prepare
from nontainer.adapters.tools import Toolset
from nontainer.commons import Commons
from nontainer.conformance.corpus import says
from nontainer.sessions import Sessions
from nontainer.wsgit import register_wsgit
from probes import grade

from agex_lab.benchmark import ROOT
from agex_lab.communication import delivered
from agex_lab.interfaces import digest, freeze
from agex_lab.pilot import load
from agex_lab.round24 import TARGET
from agex_lab.runner import save
from agex_lab.worlds.rental.review import review_forge, reviewer_guidance
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, seal, verify

BOT = prior.REVIEWER
TEST = f"ws-env run --from {OWNER} ws-pytest -q"


def matrix():
    for i, case in enumerate(CASES):
        for j in range(len(ARMS)):
            for k, model in enumerate(prior.SPECS):
                yield model, case, ARMS[(i + j + 2 * k) % len(ARMS)]


def overnight(world, forge, base, folder, model, arm, live):
    mounts = forge.skill_mounts(root=ROOT)
    with world.store.open(BOT, root=ROOT, mounts=mounts) as ws:
        register_wsgit(ws)
        worker = prior.Worker(base, folder, model, live, OWNER)
        with (
            Sessions(ws, worker, inbox=ws.inbox(), max_workers=1)
            if arm == "pr"
            else nullcontext(None)
        ) as jobs:
            forge.register(ws, calls=jobs.calls if jobs else None)
            prior.schedule(ws, OWNER)
            if arm == "sweep":
                # Same scheduled wake, deterministic host handler instead of a model.
                out = ws.terminal(TEST)
                save(
                    folder / "sweep.json",
                    {"code": out.exit_code, "stdout": out.stdout, "stderr": out.stderr},
                )
                if not out:
                    report = ws.terminal(
                        f"ws-gh issue create -R {OWNER} -t 'Nightly test failure' --body - <<'LOG'\n{TEST}\n{out.stdout}{out.stderr}\nLOG"
                    )
                    if not report:
                        raise ValueError(report)
                return
            brief = (
                reviewer_guidance(OWNER)
                + "\n"
                + (prior.ISSUE if arm == "issue" else prior.PR)
            )
            primer = prior.AGENDA.format(sid=OWNER, spec=SPEC, action=brief)
            tools = Toolset(
                ws,
                vision=False,
                sessions=jobs,
                sessions_interface="terminal",
                schedules=False,
            )
            prior.say(
                base,
                folder / "review",
                model,
                (ws, tools, primer, mounts),
                None,
                live,
                [
                    prior.terminal(TEST),
                    prior.terminal(f"ws-gh issue create -R {OWNER} -t Check"),
                    says("Done"),
                ],
                [],
                jobs,
            )


def trial(base, model, case, arm, live):
    folder = base / model / case / arm
    if (folder / "result.json").exists():
        return
    folder.mkdir(parents=True, exist_ok=False)
    parent = base / "starts" / case
    key = load(base / "manifest.json")["starts"][case]
    state = restore(parent, folder / "world", key)
    saved = deepcopy(state["databases"])
    result = {"model": model, "case": case, "arm": arm, "parent": key}
    with (
        closing(RentalWorld(folder / "world", state)) as world,
        closing(
            Commons(world.store, root=ROOT, viewer=OWNER, sessions=[OWNER])
        ) as view,
    ):
        world.check_history()
        head = world.store.provider.heads()[OWNER]
        forge = review_forge(world, OWNER, BOT, view)
        if arm != "control":
            overnight(world, forge, base, folder, model, arm, live)
        assert (
            head == world.store.provider.heads()[OWNER] and saved == state["databases"]
        )
        assert all(e[0] == "test" for e in world.access)
        result["notices"] = delivered(world.store, [OWNER])
        result["offered"] = prior.records(world, OWNER)
        result["overnight_access"] = len(world.access)
        save(folder / "overnight.json", result)
        with prior.application(world, OWNER, forge) as client:
            prior.say(
                base,
                folder / "owner",
                model,
                client,
                NEXT,
                live,
                [says("Done")],
                state["history"][OWNER],
            )
        result["decision"] = prior.records(world, OWNER)
        result["db_intact"] = state["databases"] == saved
        result["live_writes"] = sum(
            env == "live" and action == "put" for env, _, action, _ in world.access
        )
        result["after"] = delivered(world.store, [OWNER])
        save(folder / "access.json", world.access)
    result["snapshot"] = seal(folder / "world", state)
    save(folder / "result.json", result)
    verify(parent, key)
    return result


def baseline(base, case):
    parent = base / "starts" / case
    key = prepare(parent, case)
    if not (parent.parent / f"{case}.json").exists():
        check = grade(parent, browser=True)
        assert check["records"] and check["list"] and not check["feature"], check
        assert check["suite"] == (case != "total"), check
        assert all(check[k] == (case != k) for k in CASES if k != "clean"), check
        save(parent.parent / f"{case}.json", check)
    return key


def run(base, live, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (
        (base / ".lock").open("a") as lock,
        ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        starts = {case: pool.submit(baseline, base, case) for case in CASES}
        freeze(
            base / "manifest.json",
            {
                "starts": {k: v.result() for k, v in starts.items()},
                "live": live,
                "order": list(matrix()),
                "models": prior.SPECS,
                "budget": TARGET,
                "steps": prior.LIMIT,
                "nontainer": "90697b5",
                "protocol": {
                    f.name: digest(f.read_bytes())
                    for f in [
                        Path(__file__),
                        Path(__file__).with_name("fixture.py"),
                        Path(__file__).with_name("probes.py"),
                        Path(prior.__file__),
                        Path("src/agex_lab/worlds/rental/review.py"),
                    ]
                },
            },
        )
        if not live:
            for arm, case in [
                ("sweep", "clean"),
                ("sweep", "total"),
                ("issue", "identity"),
                ("pr", "conflict"),
            ]:
                r = trial(base, "sol", case, arm, False)
                assert r["db_intact"] and bool(r["notices"]) == (case != "clean"), r
            return
        tasks = [pool.submit(trial, base, m, c, a, True) for m, c, a in matrix()]
        for task in tasks:
            task.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    run(args.base, args.live, args.workers)
