"""Continue a failed contract check in its original conversation, retaining both turns."""

import argparse
import fcntl
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from .round45 import (
    EVENTS,
    EXTRA,
    MODELS,
    SPECS,
    Meter,
    RentalWorld,
    grade,
    load,
    manifest,
    passed,
    restore,
    save,
    seal,
    turn,
)


class Correction:
    rows = ()

    def __init__(self, event, text):
        self.role, self.date, self.text = event.role, event.date, text

    def prompt(self):
        return self.text


def repair(base, model, step, text):
    plan = base / "regraded-manifest.json"
    if load(plan if plan.exists() else base / "manifest.json") != manifest(True):
        raise ValueError("Different live configuration")
    event = Correction(EVENTS[step - 1], text)
    folder = base / model / f"{step:02}"
    if (folder / "world").exists() or (folder / "result.json").exists():
        raise ValueError("Already accepted")
    original = max(folder.glob("attempt-*"), key=lambda p: int(p.name.split("-")[1]))
    if passed(load(original / "checks.json")):
        raise ValueError("Only repair failed submissions")
    attempt = folder / "correction"
    attempt.mkdir()
    meter = Meter(base, model, str(attempt.relative_to(base)))
    scratch = attempt / "work"
    state = restore(original / "work", scratch)
    with (
        closing(RentalWorld(scratch, state)) as world,
        patch.dict(MODELS, SPECS),
        patch.dict(EXTRA, SPECS),
    ):
        world.check_history()
        info = turn(world, event, attempt, meter, True)
        world.check_history()
        info["heads"] = {
            s: world.store.repo.branches.get(s) for s in state["directory"]
        }
        save(attempt / "access.json", world.access)
    key = seal(scratch, state)
    with TemporaryDirectory(dir=attempt) as tmp:
        branch = Path(tmp) / "branch"
        with closing(RentalWorld(branch, restore(scratch, branch, key))) as world:
            checks = grade(world, step)
        save(attempt / "checks.json", checks)
        if not passed(checks):
            raise ValueError("Correction did not restore contract")
    info.update(
        snapshot=key, attempt=attempt.name, original=original.name, correction=text
    )
    save(attempt / "accepted.json", info)
    scratch.rename(folder / "world")
    save(folder / "result.json", info)
    print(model, step, info["calls"], info["usd"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("model", choices=SPECS)
    parser.add_argument("step", type=int, choices=range(1, len(EVENTS) + 1))
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--prompt", required=True)
    args = parser.parse_args()
    with (args.base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        repair(args.base, args.model, args.step, args.prompt)
