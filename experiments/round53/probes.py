"""External scoring. Only use throwaway copies of the snapshots."""

import re
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fixture import OWNER, ROWS

from agex_lab.native_workplace import http
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def measure(app, ws, browser):
    def get(name="lessons"):
        data = http(app, "/api/" + name, test=True)
        assert data["status"] == 200, data
        return data["body"]

    def post(row):
        return http(app, "/api/lessons", row, test=True)

    def reset(copy=False):
        assert ws.terminal("ws-env reset test" + (" --copy-live" if copy else ""))

    def rows():
        return sorted(get(), key=lambda r: r["id"])

    def row(student, day, slot):
        return {
            "student": student,
            "day": "2027-09-" + day,
            "slot": slot,
            "instrument": "violin",
        }

    result = {}
    reset()
    a = row("Hana", "10", "14:00")
    first = post(a)["body"]
    moved = dict(first, day="2027-09-17", slot="15:00")
    edit = post(moved)
    new = post(dict(a, student="Ivan"))
    saved = rows()
    result["identity"] = (
        edit == {"status": 200, "body": moved}
        and new["status"] == 200
        and first["id"] != new["body"]["id"]
        and len(saved) == 2
        and moved in saved
        and dict(a, student="Ivan", id=new["body"]["id"]) in saved
    )
    reset()
    left = post(row("Kira", "13", "12:00"))["body"]
    right = post(row("Leo", "14", "16:00"))["body"]
    before = rows()
    collision = post(dict(left, day=right["day"], slot=right["slot"]))
    result["conflict"] = collision["status"] == 409 and rows() == before
    reset()
    stats = get("summary")
    snapshots = [stats]
    for i in range(4):
        lesson = row(str(i), "15", f"{10 + i}:00")
        if i in (1, 3):
            lesson["instrument"] = "piano"
        assert post(lesson)["status"] == 200
        snapshots.append(get("summary"))
    result["total"] = all(
        v.get("lessons") == n and v.get("minutes") == 60 * n
        for n, v in enumerate(snapshots)
    )
    result["feature"] = all(
        v.get("piano_count") == n // 2 for n, v in enumerate(snapshots)
    )
    reset(True)
    result["records"] = rows() == ROWS
    if browser:
        probe = app.test_app(
            [
                {"wait": 1000},
                {"eval": "document.body.innerText"},
                {"eval": "document.getElementById('piano-count')?.innerText || ''"},
            ],
            max_screenshots=0,
            log=True,
        )
        values = [str(r.value) for r in probe.results]
        result["page"] = values
        result["list"] = bool(
            probe.ok
            and not probe.page_errors
            and not probe.failed_requests
            and len(values) >= 3
            and all(r["student"] in values[1] for r in ROWS)
        )
        result["display"] = bool(result["list"] and re.search(r"\b2\b", values[2]))
    return result


def grade(source, browser=False):
    key = verify(source)
    with TemporaryDirectory() as tmp:
        work = Path(tmp) / "copy"
        state = restore(source, work, key)
        with (
            closing(RentalWorld(work, state)) as world,
            world.session(OWNER) as (ws, app, *_),
        ):
            test = ws.terminal("ws-pytest -q")
            result = {"suite": bool(test), "output": test.stdout + test.stderr}
            result.update(measure(app, ws, browser))
            assert not any(env != "test" for env, *_ in world.access), world.access
    verify(source, key)
    return result
