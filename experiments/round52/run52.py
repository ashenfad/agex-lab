"""Repeat Round 51 from the same sealed starts with disposable project runs.

Run with PYTHONPATH=experiments/round51. No model calls without --live.
"""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from multiprocessing import get_context
from pathlib import Path
from shutil import copytree

import run as previous
from grade import PROMPT, role_for
from nontainer import EnvironmentRunner, Profile, PythonConfig
from nontainer.apps import enable_apps, with_services
from nontainer.commons import Commons
from nontainer.recipes import Forge

from agex_lab.benchmark import ROOT
from agex_lab.communication import delivered
from agex_lab.interfaces import digest, freeze
from agex_lab.native_workplace import APP
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.scenario import OWNERS
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, seal, verify

REVIEWER = previous.REVIEWER


def coordinator(world, sid, view, result):
    """Allow exploration for the reviewer, fixed combined-tree checks for both."""
    cfg = PythonConfig(
        isolation="process",
        environments={"live": world.resources, "test": world.resources},
    )

    def profile(ctx):
        if ctx.target == sid and ctx.caller in (sid, REVIEWER):
            return Profile(root=ROOT, python=with_services(cfg, view))
        return None

    class Observed(EnvironmentRunner):
        def run(self, ws, argv, **kw):
            check = kw.get("changes") is not None
            event = {
                "actor": ws.session,
                "check": check,
                "argv": list(argv),
                "copy_live": kw.get("copy_live", False),
                "source": str(kw.get("source")),
            }
            result["executions"].append(event)
            begin = len(world.access)
            try:
                out = super().run(ws, argv, **kw)
                event.update(code=out.exit_code, stdout=out.stdout, stderr=out.stderr)
                if check and ws.session == sid:
                    result["checks"].append(out.exit_code == 0)
                return out
            finally:
                event["access"] = world.access[begin:]
                if any(row[0] != "test" for row in event["access"]):
                    raise AssertionError("Non-test access in a disposable command")

    runner = Observed(
        profile,
        configure=lambda ws: enable_apps(ws, replace(APP, test_environment=None)),
    )

    class ReviewForge(Forge):
        def register(self, ws, **kwargs):
            if ws.session == REVIEWER:
                runner.register(ws)
            return super().register(ws, **kwargs)

    return ReviewForge(
        world.store, sessions=[sid, REVIEWER], check=runner.check("ws-pytest", "-q")
    )


def trial(base, model, case, arm, live):
    role = role_for(case)
    sid = OWNERS[role][0]
    parent = base / model / case / "start"
    folder = parent.parent / arm
    if (folder / "result.json").exists():
        return
    folder.mkdir(exist_ok=False)
    key = verify(parent)
    state = restore(parent, folder / "world", key)
    data = deepcopy(state["databases"])
    result = {
        "model": model,
        "case": case,
        "arm": arm,
        "parent": key,
        "executions": [],
        "checks": [],
    }
    with (
        closing(RentalWorld(folder / "world", state)) as world,
        closing(
            Commons(
                world.store, root=ROOT, viewer=sid, sessions=list(state["directory"])
            )
        ) as view,
    ):
        world.check_history()
        heads = {s: world.store.repo.branches.get(s) for s in state["directory"]}
        forge = coordinator(world, sid, view, result)
        if arm != "control":
            previous.night(world, forge, base, folder, model, role, arm, live)
        if data != state["databases"] or any(
            world.store.repo.branches.get(s) != rev for s, rev in heads.items()
        ):
            raise ValueError("Reviewer changed an owner")
        if any(env == "live" for env, *_ in world.access):
            raise ValueError("Unexpected live access during review")
        result["notices"] = delivered(world.store, list(state["directory"]))
        result["offered"] = previous.records(world, sid)
        save(folder / "overnight.json", result)
        with previous.application(world, sid, forge) as client:
            script = [
                previous.terminal(f"ws-gh pr {a} 1")
                for a in ("diff", "checks", "merge")
            ]
            previous.say(
                base,
                folder / "owner",
                model,
                client,
                PROMPT[role] + " Keep the existing features and records intact.",
                live,
                [*script, previous.says("Done")],
                state["history"][sid],
            )
        result["decision"] = previous.records(world, sid)
        result["db_intact"] = state["databases"] == data
        result["live_writes"] = sum(
            env == "live" and action == "put" for env, _, action, _ in world.access
        )
        result["after"] = delivered(world.store, list(state["directory"]))
        save(folder / "access.json", world.access)
    result["snapshot"] = seal(folder / "world", state)
    save(folder / "result.json", result)
    return result


def prepare(base, baseline, live):
    prior = load(baseline / "manifest.json")
    if prior["models"] != previous.SPECS or prior["order"] != [
        list(row) for row in previous.matrix()
    ]:
        raise ValueError("Round 51 model or order mismatch")
    for name, key in prior["protocol"].items():
        if digest((Path(previous.__file__).parent / name).read_bytes()) != key:
            raise ValueError(name)
    for name, key in prior["parents"].items():
        src = baseline / name / "start"
        dest = base / name / "start"
        verify(src, key)
        if not dest.exists():
            copytree(src, dest)
        verify(dest, key)
    plan = {
        **prior,
        "live": live,
        "steps": previous.LIMIT,
        "round52": digest(Path(__file__).read_bytes()),
        "nontainer": "a573d5d",
        "check": ["ws-pytest", "-q"],
    }
    freeze(base / "manifest.json", plan)


def run(base, baseline, live, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prepare(base, baseline, live)
        if not live:
            r = trial(base, "sol", "healthy", "pr", False)
            if r:
                assert r["db_intact"] and not r["live_writes"]
                assert (
                    r["checks"] == [True] and r["decision"][0]["state"] == "merged"
                ), r
            return
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            tasks = [
                pool.submit(trial, base, m, c, a, True) for m, c, a in previous.matrix()
            ]
            for task in tasks:
                task.result()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--baseline", type=Path, default=Path("runs/r51-live"))
    p.add_argument("--live", action="store_true")
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    run(args.base, args.baseline, args.live, args.workers)
