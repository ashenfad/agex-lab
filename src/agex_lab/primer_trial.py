"""Round 10. Vary only the instructions about finding and using libraries."""

import argparse
import fcntl
import json
import random
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import ergonomics, reuse
from .benchmark import archive
from .calendar_recheck import CORE, FIXED
from .commons import protocol
from .connected import solve
from .ergonomics import EXTRA, SPECS, Meter, sdk
from .evolution import ACCESS, CONFIG, PRIMER
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Live, save

TARGET = 3.0
PROCEDURE = (
    "Before implementing substantial functionality, check ws-commons search for existing "
    "libraries that could help. Inspect promising candidates and prefer reusing them "
    "with ws-lib install when they fit."
)
WHY = "This keeps your code smaller and makes future updates easier."
VARIANTS = {"info": "", "procedure": PROCEDURE, "rationale": PROCEDURE + " " + WHY}
CASES = ("calendar", "game", "incompatible", "trivial")
TRIVIAL = "Read input.json, a JSON array. Write just its number of entries as a JSON integer in answer.json. Keep input.json unchanged."
OTHER = FIXED.replace(b'blocks = list(case["busy"])', b"blocks = []").replace(
    b"    return sorted(", b'    blocks.extend(case["busy"])\n    return sorted('
)


def jobs():
    rows = [(m, c, a) for m in SPECS for c in CASES for a in VARIANTS]
    random.Random(1001).shuffle(rows)
    return rows


def peers(case):
    catalog = {d: (reuse.package(d), None) for d in reuse.LIBS}
    files = catalog["calendar"][0]
    files[CORE] = OTHER if case == "incompatible" else FIXED
    # Both listings describe the same API. The differing contract is visible
    # in ABOUT and the implementation, not in a label or the search summary.
    rule = (
        "Fixed busy entries take priority over openings."
        if case == "incompatible"
        else "Openings take priority over fixed busy entries."
    )
    files["shared/slotkit/ABOUT.md"] += (rule + "\n").encode()
    return catalog


def data(case, sample):
    if case == "trivial":
        return [19, 0, 19, 37, -1, 4, 7]
    if case == "game":
        return reuse.data("game-complex", sample)
    rows = reuse.data("calendar-complex", sample)
    if sample == 0:
        # The visible example does not distinguish the two calendar rules.
        for i, row in enumerate(rows):
            row["openings"] = [[53 + i, 61 + i]]
    if sample == 2:
        rows.append(
            {
                "starts": [25, 21, 16, 12, 10, 5],
                "length": 5,
                "busy": [[10, 30]],
                "series": [],
                "openings": [[12, 26]],
            }
        )
    return rows


def prepare(job):
    from .library_options import library_primer

    _, case, arm = job
    prompt = (
        TRIVIAL
        if case == "trivial"
        else reuse.setup(
            None,
            None,
            "game-complex" if case == "game" else "calendar-complex",
            "isolated",
        )[2]
    )
    tree = {"input.json": json.dumps(data(case, 0)).encode()}
    history = peers(case)
    primer = "\n".join(filter(None, [PRIMER, ACCESS, VARIANTS[arm], library_primer()]))
    kw = {
        "prompt": prompt,
        "tree": tree,
        "history": history,
        "primer": primer,
        "config": CONFIG,
    }

    def hashes(t):
        return {k: digest(v) for k, v in t.items()}

    request = {
        "primer": primer,
        "prompt": prompt,
        "inputs": hashes(tree),
        "peers": {k: hashes(t) for k, (t, _) in history.items()},
    }
    return kw, request


def manifest():
    return {
        "study": "reuse-primer",
        "models": SPECS,
        "target": TARGET,
        "settings": CONFIG,
        "jobs": jobs(),
        "sdk": sdk(),
        "code": protocol(
            [
                "primer_trial",
                "calendar_recheck",
                "reuse",
                "connected",
                "evolution",
                "runner",
                "ergonomics",
                "benchmark",
                "commons",
                "interfaces",
                "discovery",
                "pilot",
            ]
        ),
    }


def execute(job, *, base):
    key = "/".join(job)
    folder = base / key
    folder.mkdir(parents=True, exist_ok=True)
    kw, request = prepare(job)
    freeze(folder / "request.json", request)
    if not (folder / "result.json").exists():
        meter = Meter(base, job[0], key)
        with patch.dict(MODELS, EXTRA):
            provider = Live(meter)
        client = provider.model.provider.client
        timeout = copy(client.timeout)
        timeout.connect = 30
        client.timeout = timeout
        with patch.object(ergonomics, "TARGET", TARGET):
            result, trace, tree = solve(provider, **kw)
        save(folder / "trace.json", trace)
        (folder / "tree.tar").write_bytes(archive(tree))
        result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{key} stopped: {result['message']}")
    print(
        key, result["status"], result["requests"], round(result["usd"], 5), flush=True
    )


def run(base, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest())
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            list(pool.map(partial(execute, base=base), jobs()))
        freeze(base / "manifest.json", manifest())
        ledger = load(base / "ledger.json")
        print(
            len(ledger),
            "calls",
            sum(c["usd"] for c in ledger),
            "USD",
            sum(c["reserved"] for c in ledger),
            "outstanding",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    run(args.output.resolve(), args.workers)
