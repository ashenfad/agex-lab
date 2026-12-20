"""Grow independent rental applications and archive each event as a fork point."""

import argparse
import fcntl
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agex import Agent
from agex.record import dump_run

from .commons import protocol
from .ergonomics import EXTRA, sdk
from .interfaces import freeze
from .pilot import load
from .round24 import TARGET
from .round30_models import MODELS30, Meter, Provider
from .runner import MODELS, export_tree, save
from .worlds.rental.controls import scripted
from .worlds.rental.grading import grade, import_rows, passed
from .worlds.rental.scenario import EVENTS, OWNERS
from .worlds.rental.world import RentalWorld, initial
from .worlds.snapshots import restore, seal, verify

SPECS = {m: MODELS30[m] for m in ("sol", "deepseek")}
LIMIT = 40


def manifest(live):
    return {
        "live": live,
        "models": SPECS if live else {"scripted": "scripted"},
        "target": TARGET,
        "steps": LIMIT,
        "sdk": sdk(),
        "agex": version("agex"),
        "curation": False,
        "code": protocol(
            [
                "round45",
                "round24",
                "round27",
                "round30_models",
                "runner",
                "primers",
                "native_workplace",
                "workplace",
            ]
        )
        | world_hashes(),
    }


def world_hashes():
    from .interfaces import digest

    root = Path(__file__).parent
    return {
        str(p.relative_to(root)): digest(p.read_bytes())
        for p in (root / "worlds").rglob("*.py")
    }


def turn(world, event, folder, meter, live):
    sid, title, *_ = OWNERS[event.role]
    world.register(sid, title)
    world.state["date"] = event.date
    history = world.state["history"][sid]
    with world.session(sid) as (ws, app, tools, primer, mounts):
        before = export_tree(ws, mounts)
        provider = Provider(meter) if live else scripted(event.role, len(history) + 1)
        agent = Agent(provider, primer=primer, max_steps=LIMIT)
        with closing(agent.session(ws, toolset=tools)) as session:
            if [r.run_id for r in session.runs] != history:
                raise ValueError("Wrong session history")
            save(
                folder / "input.json",
                {
                    "prior": history,
                    "prompt": event.prompt(),
                    "system": session._system().text,
                    "tools": {t.name: t.description for t in tools.tools()},
                },
            )
            started = time.monotonic()
            out = session.say(event.prompt())
            seconds = round(time.monotonic() - started, 2)
            trace = dump_run(session.runs[-1])
            save(folder / "trace.json", trace)
        after = export_tree(ws, mounts)
        history.append(trace["run_id"])
        result = {
            "status": out.status,
            "error": out.message,
            "calls": len(meter.calls),
            "usd": sum(c["usd"] for c in meter.calls),
            "seconds": seconds,
            "role": event.role,
            "date": event.date,
            "run": trace["run_id"],
            "files": sorted(after),
            "changed": sorted(
                p for p in before.keys() | after.keys() if before.get(p) != after.get(p)
            ),
            "live_writes": sum(
                env == "live" and op == "put" for env, _, op, _ in world.access
            ),
        }
        save(folder / "turn.json", result)
        if out.status != "completed" or meter.stopped:
            raise RuntimeError(f"Stopped at {folder} ({out.status})")
        import_rows(app, event)
    world.state["events"].append(
        {
            "role": event.role,
            "date": event.date,
            "request": event.prompt(),
            "rows": event.rows,
            "run": trace["run_id"],
        }
    )
    return result


def grow(base, model, live):
    root = base / model
    root.mkdir(exist_ok=True)
    previous = None
    with patch.dict(MODELS, SPECS), patch.dict(EXTRA, SPECS):
        for step, event in enumerate(EVENTS, 1):
            folder = root / f"{step:02}"
            if (folder / "result.json").exists():
                result = load(folder / "result.json")
                verify(folder / "world", result["snapshot"])
            else:
                folder.mkdir(exist_ok=True)
                attempt = folder / f"attempt-{len(list(folder.glob('attempt-*'))) + 1}"
                attempt.mkdir()
                meter = Meter(base, model, str(attempt.relative_to(base)))
                scratch = attempt / "work"
                if previous:
                    state = restore(
                        previous / "world",
                        scratch,
                        load(previous / "result.json")["snapshot"],
                    )
                else:
                    scratch.mkdir()
                    state = initial()
                with closing(RentalWorld(scratch, state)) as world:
                    if not previous:
                        world.seed()
                    world.check_history()
                    result = turn(world, event, attempt, meter, live)
                    world.check_history()
                    result["heads"] = {
                        s: world.store.repo.branches.get(s) for s in state["directory"]
                    }
                    save(attempt / "access.json", world.access)
                key = seal(scratch, state)
                with TemporaryDirectory(dir=attempt) as tmp:
                    fork = Path(tmp) / "fork"
                    copy = restore(scratch, fork, key)
                    with closing(RentalWorld(fork, copy)) as world:
                        checks = grade(world, step)
                    save(attempt / "checks.json", checks)
                    if not passed(checks):
                        raise ValueError(f"Business checks failed at {attempt}")
                result.update(snapshot=key, attempt=attempt.name)
                save(attempt / "accepted.json", result)
                scratch.rename(folder / "world")
                save(folder / "result.json", result)
            previous = folder
            print(
                model,
                step,
                event.role,
                result["calls"],
                round(result["usd"], 4),
                result["snapshot"][:10],
                flush=True,
            )


def run(base, live=False):
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan = manifest(live)
        freeze(base / "manifest.json", plan)
        if live:
            with ProcessPoolExecutor(
                max_workers=2, mp_context=get_context("spawn")
            ) as pool:
                jobs = [
                    pool.submit(grow, base, model, live) for model in plan["models"]
                ]
                for job in jobs:
                    job.result()
        else:
            grow(base, "scripted", False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.base, args.live)
