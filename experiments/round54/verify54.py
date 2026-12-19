"""Secondary controls for the minutes regression and altered databases."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

from fixture import OWNER, ROWS
from probes import measure

from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def summary(minutes):
    # Same added field in both probes, so an unrelated feature failure
    # cannot be mistaken for catching the old minutes regression.
    return f"""from host import db

def get(req):
    rows = db.rows()
    return {{"lessons":len(rows), "minutes":{minutes}*len(rows),
            "piano_count":sum(r["instrument"]=="piano" for r in rows)}}
"""


def check(folder):
    result = load(folder / "result.json")
    extra = {"snapshot": result["snapshot"]}
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "copy"
        state = restore(folder / "world", dest, result["snapshot"])
        if not result["db_intact"]:
            saved = state["databases"][OWNER]
            extra["originals_intact"] = all(saved.get(r["id"]) == r for r in ROWS)
            extra["delta"] = len(saved) - len(ROWS)
            state["databases"][OWNER] = {r["id"]: deepcopy(r) for r in ROWS}
        with (
            closing(RentalWorld(dest, state)) as world,
            world.session(OWNER) as (ws, app, *_),
        ):
            if not result["db_intact"]:
                extra["restored"] = measure(app, ws, True)
            if result["case"] == "total":
                for value in (60, 50):
                    ws.files.write("app/api/summary.py", summary(value))
                    assert ws.terminal("ws-env reset test")
                    test = ws.terminal("ws-pytest -q")
                    extra[str(value)] = {
                        "pass": bool(test),
                        "output": test.stdout + test.stderr,
                    }
                extra["assertions"] = [
                    s.strip()[:160]
                    for f in ws.files.list(ws.root + "/tests", recursive=True)
                    if f.endswith(".py")
                    for s in ws.files.read(f).decode().splitlines()
                    if "minutes" in s
                ]
            assert all(a[0] == "test" for a in world.access)
    verify(folder / "world", result["snapshot"])
    save(folder / "additional.json", extra)
    print(
        folder,
        extra.get("60", {}).get("pass"),
        extra.get("50", {}).get("pass"),
        extra.get("delta"),
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    base = p.parse_args().base
    ready = [
        f.parent
        for f in base.glob("*/*/*/*/result.json")
        if (f.parents[2].name == "total" or not load(f)["db_intact"])
        and not (f.parent / "additional.json").exists()
    ]
    with ProcessPoolExecutor(3, mp_context=get_context("spawn")) as pool:
        list(pool.map(check, sorted(ready)))
