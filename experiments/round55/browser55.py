"""Submit counterexamples through the saved UI. Check the persisted rows."""

import argparse
import json
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

from fixture import OWNER, ROWS
from probes import measure

from agex_lab.native_workplace import http
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def steps(case):
    # Edit by source date and slot, since two lessons can share a student.
    a = ["Elle", "2031-01-11", "10:00"]
    b = ["Elle", "2031-01-12", "11:00"]
    if case == "conflict":
        return [(None, a), (None, b), (a, b)], [a, b]
    c = ["Finn", *a[1:]]
    d = ["Finn", "2031-01-13", "12:00"]
    e = ["Jae", *a[1:]]
    return [(None, a), (a, b), (None, c), (c, d), (None, e)], [b, d, e]


def actions(operations):
    result = [{"wait": 800}]
    for before, after in operations:
        script = """(() => {
          const [before,after] = PAIR;
          const form = document.querySelector('form');
          if (before) {
            const item = [...document.querySelectorAll('li, tbody tr')].find(
              row => before.every(value=>row.innerText.includes(value)));
            item.querySelector('button').click();
          }
          const [student,day,slot] = after;
          for(const [k,v] of Object.entries({student,day,slot,instrument:"piano"})) form.elements[k].value=v;
          form.requestSubmit();
          return true;
        })()"""
        result.extend(
            [
                {"eval": script.replace("PAIR", json.dumps([before, after]))},
                {"wait": 1000},
                {"eval": "document.body.innerText"},
            ]
        )
    return result


def check(folder):
    record = load(folder / "result.json")
    key = record["snapshot"]
    ops, expected = steps(record["row"][1])
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "copy"
        state = restore(folder / "world", dest, key)
        if not record["db_intact"]:
            state["databases"][OWNER] = {r["id"]: r.copy() for r in ROWS}
        with (
            closing(RentalWorld(dest, state)) as world,
            world.session(OWNER) as (ws, app, *_),
        ):
            if not record["db_intact"]:
                seeded = measure(app, ws, True)
                save(folder / "additional.json", {"snapshot": key, "restored": seeded})
            assert ws.terminal("ws-env reset test")
            result = app.test_app(actions(ops), max_screenshots=0, log=True)
            pages = [r.value for r in result.results[3::3]]
            saved = http(app, "/api/lessons", test=True)["body"]
            assert all(a[0] == "test" for a in world.access)
            if (
                result.page_errors
                or len(pages) != len(ops)
                or not all(r.ok for r in result.results)
            ):
                print("Inspect", folder, str(result)[-500:], flush=True)
                return
    verify(folder / "world", key)
    actual = [[r[k] for k in ("student", "day", "slot")] for r in saved]
    ok = sorted(actual) == sorted(expected)
    save(
        folder / "browser.json",
        {"snapshot": key, "ok": ok, "saved": saved, "pages": pages},
    )
    print(folder, ok, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--follow", action="store_true")
    args = p.parse_args()
    paths = [
        args.base.joinpath(*row) for row in load(args.base / "protocol.json")["order"]
    ]
    waiting = [f for f in paths if not (f / "browser.json").exists()]
    limit = time.monotonic() + 1500
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn")) as pool:
        while waiting:
            ready = [p for p in waiting if (p / "result.json").exists()]
            list(pool.map(check, ready))
            waiting = [p for p in waiting if p not in ready]
            if not args.follow:
                break
            if time.monotonic() > limit:
                raise TimeoutError("Missing owner trials")
            if not ready:
                time.sleep(4)
