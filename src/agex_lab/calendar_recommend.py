"""Supplemental eight-cell Round 20 replay with one edit to the service description."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import calendar_service, calendar_trial
from .calendar_report import audit, report
from .commons import protocol
from .interfaces import freeze
from .pilot import load

NOTE = """For reusable Python apps we recommend the optional agenda client. It handles
pagination and access denial. See /commons/agenda/ABOUT.md before implementing
the raw calls below.
"""
ABOUT = calendar_service.ABOUT.replace("In Python use:", NOTE + "In Python use:")
TARGET = 1.5


def execute(job, *, base):
    with (
        patch.object(calendar_service, "ABOUT", ABOUT),
        patch.object(calendar_trial, "TARGET", TARGET),
    ):
        calendar_trial.execute(job, base=base)


def run(prior, base, live):
    plan = calendar_trial.manifest()
    jobs = [j for j in plan["jobs"] if j[2:] == ("ambient", "optional")]
    plan.update(study="calendar-recommendation", jobs=jobs, about=ABOUT, target=TARGET)
    plan["code"].update(protocol(["calendar_recommend"]))
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", plan)
        with (
            patch.object(calendar_service, "ABOUT", ABOUT),
            calendar_service.world(jobs[0]) as (ws, _, _, _),
        ):
            assert NOTE in ws.terminal("cat /commons/calendar/ABOUT.md").stdout
        if live:
            ledger = (
                load(base / "ledger.json") if (base / "ledger.json").exists() else []
            )
            if any(
                r["reserved"] or not (base / r["label"] / "result.json").exists()
                for r in ledger
            ):
                raise ValueError("Inspect interrupted trial")
            todo = [j for j in jobs if not base.joinpath(*j, "result.json").exists()]
            with ProcessPoolExecutor(
                max_workers=4, mp_context=get_context("spawn")
            ) as pool:
                list(pool.map(partial(execute, base=base), todo))
        if (base / "ledger.json").exists():
            with patch.object(calendar_service, "ABOUT", ABOUT):
                report(audit(base, plan, prior))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.prior, args.base, args.live)
