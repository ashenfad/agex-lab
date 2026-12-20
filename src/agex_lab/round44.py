"""Run matched persistent rental worlds. Defaults to offline scripted controls."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex import Agent
from agex.record import dump_run

from .benchmark import archive
from .commons import protocol
from .ergonomics import EXTRA, sdk
from .interfaces import digest
from .rental import ledger, timeline
from .rental_controls import scripted
from .rental_workspace import LAYOUTS, TEAM, Business
from .round24 import TARGET
from .round30_models import MODELS30, Meter, Provider
from .runner import MODELS, export_tree, save

MODELS44 = {k: MODELS30[k] for k in ("sol", "deepseek")}
CREDITS = (10, 15)
CALLS = 40


def conduct(business, request, folder, meter, live, prior):
    role = request.role
    business.start(role)
    business.data = ledger(bool(request.credit))
    with business.session(role) as (ws, _, tools, primer, base, mounts):
        before = export_tree(ws, mounts)
        provider = Provider(meter) if live else scripted(request, business.shared)
        agent = Agent(provider, primer=primer, max_steps=CALLS)
        with closing(agent.session(ws, toolset=tools)) as session:
            if [run.run_id for run in session.runs] != prior:
                raise ValueError("Session history drift")
            save(
                folder / "input.json",
                {
                    "prompt": request.prompt,
                    "system": session._system().text,
                    "prior": prior,
                    "tools": {t.name: t.description for t in tools.tools()},
                },
            )
            start = time.monotonic()
            result = session.say(request.prompt)
            elapsed = time.monotonic() - start
            prior.append(session.runs[-1].run_id)
            save(folder / "trace.json", dump_run(session.runs[-1]))
        after = export_tree(ws, mounts)
        data = archive(after)
        (folder / "tree.tar").write_bytes(data)
        if result.status == "completed":
            business.publish(ws, base)
        return {
            "role": role,
            "status": result.status,
            "error": result.message,
            "seconds": round(elapsed, 2),
            "usd": sum(r["usd"] for r in meter.calls),
            "calls": len(meter.calls),
            "tree": digest(data),
            "changed": sorted(
                p for p in before.keys() | after.keys() if before.get(p) != after.get(p)
            ),
            "project": business.store.repo.branches.get(TEAM)
            if business.shared
            else None,
        }


def trajectory(base, live, job):
    model, layout, credit = job
    root = base / model / layout / str(credit)
    root.mkdir(parents=True)
    histories = {}
    with (
        closing(Business(root / "store", layout)) as business,
        patch.dict(MODELS, MODELS44),
        patch.dict(EXTRA, MODELS44),
    ):
        for step, request in enumerate(timeline(credit), 1):
            folder = root / str(step)
            folder.mkdir()
            meter = Meter(base, model, str(folder.relative_to(base)))
            result = conduct(
                business,
                request,
                folder,
                meter,
                live,
                histories.setdefault(request.role, []),
            )
            checks = business.grade(request.credit)
            save(folder / "checks.json", checks)
            result["pass"] = {
                role: all(c["ok"] for c in cases.values())
                for role, cases in checks.items()
            }
            save(folder / "result.json", result)
            print(
                meter.label,
                result["status"],
                result["calls"],
                round(result["usd"], 4),
                result["pass"],
                flush=True,
            )
            if meter.stopped or result["status"] != "completed":
                return False
            if not live and not all(result["pass"].values()):
                return False
    return True


def run(base, live=False, workers=4):
    base.mkdir(parents=True, exist_ok=False)
    jobs = [
        (m, layout, credit)
        for credit in (CREDITS if live else CREDITS[:1])
        for m in (MODELS44 if live else ["scripted"])
        for layout in LAYOUTS
    ]
    save(
        base / "manifest.json",
        {
            "live": live,
            "sdk": sdk(),
            "agex": version("agex"),
            "models": MODELS44,
            "jobs": jobs,
            "target": TARGET,
            "curator": False,
            "max_calls": CALLS,
            "code": protocol(
                [
                    "round44",
                    "rental",
                    "rental_workspace",
                    "rental_controls",
                    "workplace",
                    "native_workplace",
                    "runner",
                    "round24",
                    "round27",
                    "round30_models",
                    "primers",
                ]
            ),
        },
    )
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=get_context("spawn")
    ) as pool:
        futures = [pool.submit(trajectory, base, live, job) for job in jobs]
        if not all(f.result() for f in futures):
            raise RuntimeError("Incomplete trajectory. Inspect the saved results.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    run(args.base, args.live, args.workers)
