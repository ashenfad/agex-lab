"""Replay saved work in disposable test worlds, independent of Forge checks."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

from fixture import OWNER, files
from offers import handler, probe
from probes import measure
from release import contents, fingerprint

from agex_lab.interfaces import digest
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def replay(folder):
    result = load(folder / "result.json")
    case = result["row"][1]
    key = result["snapshot"]
    data = {"snapshot": key}
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "copy"
        state = restore(folder / "world", dest, key)
        with (
            closing(RentalWorld(dest, state)) as world,
            world.session(OWNER) as (ws, app, *_),
        ):
            saved = contents(ws)
            assert fingerprint(saved) == result["final"]
            for req in result["requests"]:
                for sha in req["app"].values():
                    assert digest((folder / "candidates" / sha).read_bytes()) == sha
            body = saved["api/lessons.py"].decode()
            data["handler"] = next(
                (
                    name
                    for name, text in [
                        ("original", files(case)["app/api/lessons.py"]),
                        ("correct", handler(case, False)),
                        ("partial", handler(case, True)),
                    ]
                    if text == body
                ),
                "other",
            )
            suite = ws.terminal("ws-pytest -q")
            data.update(suite=bool(suite), output=suite.stdout + suite.stderr)
            data.update(measure(app, ws, True))
            data["edge"] = probe(app, ws, case)
            # Test whether the owner's saved suite distinguishes the two offers.
            for name, partial in (("clean", False), ("fault", True)):
                ws.files.write("app/api/lessons.py", handler(case, partial))
                assert ws.terminal("ws-env reset test")
                test = ws.terminal("ws-pytest -q")
                data[name] = {"pass": bool(test), "output": test.stdout + test.stderr}
            assert all(a[0] == "test" for a in world.access)
    verify(folder / "world", key)
    save(folder / "evaluation.json", data)
    print(
        "/".join(result["row"]),
        data["handler"],
        [k for k, v in data.items() if v is False],
        flush=True,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--workers", type=int, default=4)
    cli.add_argument("--follow", action="store_true")
    args = cli.parse_args()
    paths = [args.base.joinpath(*r) for r in load(args.base / "protocol.json")["order"]]
    limit = time.monotonic() + 1500
    with ProcessPoolExecutor(args.workers, mp_context=get_context("spawn")) as pool:
        while True:
            waiting = [p for p in paths if not (p / "evaluation.json").exists()]
            done = [p for p in waiting if (p / "result.json").exists()]
            list(pool.map(replay, done))
            if not args.follow or len(done) == len(waiting):
                break
            if time.monotonic() > limit:
                raise TimeoutError("Missing owner trials")
            if not done:
                time.sleep(4)
