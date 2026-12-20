"""Run the prior independent probes on closed owner worlds and compare candidates."""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

from fixture import OWNER
from nontainer import Ref
from probes import measure
from release import contents, fingerprint
from score53 import regression

from agex_lab.interfaces import digest
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def score(folder):
    record = load(folder / "result.json")
    base = folder.parents[3]
    start = load(base / "manifest.json")["inputs"]["/".join(folder.parts[-4:-1])]
    case = record["case"]
    key = record["snapshot"]
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "copy"
        state = restore(folder / "world", path, key)
        with (
            closing(RentalWorld(path, state)) as world,
            world.session(OWNER) as (ws, app, *_),
        ):
            assert fingerprint(contents(ws)) == record["final"]
            changed = world.store.changes(Ref.parse(start["head"]), ws.ref)
            tests = ws.terminal("ws-pytest -q")
            result = {
                "suite": bool(tests),
                "output": tests.stdout + tests.stderr,
                "paths": [f.path for f in changed.files],
                "snapshot": key,
            }
            result.update(measure(app, ws, True))
            if case in ("identity", "conflict"):
                result["regression"] = regression(ws, case)
            assert all(r[0] == "test" for r in world.access)
        for request in record["requests"]:
            for sha in request["app"].values():
                assert digest((folder / "candidates" / sha).read_bytes()) == sha
    verify(folder / "world", key)
    save(folder / "evaluation.json", result)
    print(folder, [k for k, v in result.items() if v is False], flush=True)


def main(base, workers, follow):
    folders = [base.joinpath(*r) for r in load(base / "manifest.json")["order"]]
    deadline = time.monotonic() + 900
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
        while True:
            pending = [f for f in folders if not (f / "evaluation.json").exists()]
            ready = [f for f in pending if (f / "result.json").exists()]
            list(pool.map(score, ready))
            if len(pending) == len(ready) or not follow:
                break
            if time.monotonic() > deadline:
                raise TimeoutError("Some owner runs are still missing")
            if not ready:
                time.sleep(4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    main(args.base, args.workers, args.follow)
