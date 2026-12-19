"""Verify Round 51's proposed defects on disposable Round 45 worlds."""

import argparse
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from agex_lab.worlds.rental.grading import grade, passed
from agex_lab.worlds.rental.scenario import EVENTS, OWNERS
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify

PARENTS = {
    "sol": "077885615fdda05c99696465a2a61e79d5925162bd385954774d02d440a4d97b",
    "deepseek": "a5fe75eab9cd64a88a0a13fab466ed4523fd8d3f2def73429eed4edf7f29dc38",
}

# One matching expression per saved implementation. Never patch agent repairs.
DEFECTS = {
    "staffing": {
        "sol": ("totals.py", "paid(row) - 480", "paid(row) - 540"),
        "deepseek": (
            "_shifts.py",
            "OVERTIME_THRESHOLD = 480",
            "OVERTIME_THRESHOLD = 540",
        ),
    },
    "inventory": {
        model: ("totals.py", "physical - damaged - held", "physical - damaged")
        for model in PARENTS
    },
    "reservations": {
        "sol": (
            "totals.py",
            "r['units'] * (r['due'] - r['pickup'])",
            "(r['due'] - r['pickup'])",
        ),
        "deepseek": ("_store.py", "unit_minutes += row_units * (", "unit_minutes += ("),
    },
}
FIELDS = {"staffing": "overtime", "inventory": "usable", "reservations": "unit_minutes"}


def seed(world, builder, role):
    path, old, new = DEFECTS[role][builder]
    with world.session(OWNERS[role][0]) as (ws, *_):
        target = "app/api/" + path
        source = ws.files.read(target).decode()
        if source.count(old) != 1:
            raise ValueError(f"Unexpected {builder} {role} source")
        ws.files.write(target, source.replace(old, new))
        ws.index.commit("Update totals")


def verify_defect(grades, target):
    failures = []
    for role, days in grades.items():
        for day, case in days.items():
            if not case["records"]:
                raise ValueError(f"Bad records for {role} on {day}")
            if case["totals"]:
                continue
            _, response, _, expected = case["detail"]
            actual = response["body"]
            if (
                role != target
                or response["status"] != 200
                or not isinstance(actual, dict)
            ):
                raise ValueError(f"Unrelated failure for {role} on {day}")
            wrong = {k for k in expected if expected[k] != actual.get(k)}
            if wrong != {FIELDS[target]} or type(actual.get(FIELDS[target])) not in (
                float,
                int,
            ):
                raise ValueError(f"Unexpected totals delta {wrong}")
            failures.append(day)
    if not failures:
        raise ValueError(f"Undetected {target} defect")
    return failures


def preflight(archive):
    for builder, digest in PARENTS.items():
        source = archive / builder / "07" / "world"
        for target in (None, *DEFECTS):
            with TemporaryDirectory() as tmp:
                dest = Path(tmp) / "world"
                state = restore(source, dest, digest)
                with closing(RentalWorld(dest, state)) as world:
                    world.check_history()
                    if target:
                        seed(world, builder, target)
                    grades = grade(world, len(EVENTS))
                    if target:
                        print(
                            builder,
                            target,
                            FIELDS[target],
                            verify_defect(grades, target),
                        )
                    elif not passed(grades):
                        raise ValueError(f"Unhealthy {builder} baseline")
                    else:
                        print(builder, "healthy")
        verify(source, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Round 45 run directory")
    preflight(parser.parse_args().archive)
