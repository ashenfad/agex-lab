"""Capture Studio prompts offline. Use --live only for metered model calls."""

import argparse
import fcntl
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.providers import Settings
from agex.record import dump_run

from . import ergonomics
from .benchmark import archive
from .commons import protocol
from .ergonomics import EXTRA, SPECS, Meter
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Live, save
from .skill_study import (
    ARMS,
    CASES,
    INPUTS,
    guides,
    jobs,
    revise,
    seed,
    studio,
    surface,
)

TARGET = 3.0
LIMITS = {"steps": 12, "output": 2048}


def snapshot(s):
    return surface(s) | {"guides": guides(s.ws)}


def check_arms(docs):
    baseline = docs["current"]
    for arm in ARMS:
        data = docs[arm]
        if (
            data["system"] != revise(baseline["system"], arm)
            or data["tools"] != baseline["tools"]
        ):
            raise ValueError(f"Unmatched system or tools in {arm}")
        changes = {
            k
            for k in data["guides"].keys() | baseline["guides"].keys()
            if data["guides"].get(k) != baseline["guides"].get(k)
        }
        if changes != (
            {"building-apps", "scheduling"} if arm in ("skills", "both") else set()
        ):
            raise ValueError(f"Unmatched guides in {arm}")
    if docs["skills"]["guides"] != docs["both"]["guides"]:
        raise ValueError("Different compact guides")


def capture(base):
    docs = {}
    for arm in ARMS:
        with studio(arm=arm) as s:
            docs[arm] = snapshot(s)
            freeze(base / f"{arm}.json", docs[arm])
    check_arms(docs)
    for loop, team in [("agno", False), ("agno", True), ("agex", True)]:
        with studio(loop, team=team) as s:
            freeze(base / f"{loop}-{'team' if team else 'solo'}.json", snapshot(s))


def plan():
    import nontainer_studio

    root = Path(nontainer_studio.__file__).parent
    return {
        "jobs": jobs() + jobs(True),
        "models": SPECS,
        "target": TARGET,
        "limits": LIMITS,
        "cases": CASES,
        "inputs": INPUTS,
        "versions": {
            n: version(n)
            for n in (
                "agex",
                "agno",
                "nontainer",
                "sandtrap",
                "termish",
                "monkeyfs",
                "genai-prices",
            )
        },
        "code": protocol(
            [
                "skill_trial",
                "skill_study",
                "runner",
                "interfaces",
                "ergonomics",
                "benchmark",
            ]
        ),
        "studio": {p.name: digest(p.read_bytes()) for p in sorted(root.glob("*.py"))},
    }


def export(ws):
    tree = {}
    for path in ws.files.list(ws.root, recursive=True):
        name = path.removeprefix(ws.root + "/")
        if not name.startswith("skills/") and ws.files.fs.isfile(path):
            tree[name] = ws.files.read(path)
    return tree


def execute(job, *, base):
    model, case, arm = job
    key = "/".join(job)
    folder = base / key
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "result.json").exists():
        return
    meter = Meter(base, model, key)
    with patch.dict(MODELS, EXTRA):
        provider = Live(meter)
    with studio(arm=arm, provider=provider) as s:
        seed(s.ws, case)
        if snapshot(s) != load(base / f"{arm}.json"):
            raise ValueError("Rendered instructions drifted")
        session = s.driver.session
        session.agent.max_steps = LIMITS["steps"]
        session.agent.settings = Settings(
            max_tokens=LIMITS["output"], extra={"timeout": 90}
        )
        start = time.monotonic()
        with patch.object(ergonomics, "TARGET", TARGET):
            out = session.say(CASES[case])
        if provider.failure or out.status == "interrupted":
            raise RuntimeError(f"{key} interrupted: {provider.failure} {out.message}")
        save(folder / "trace.json", dump_run(session.runs[-1]))
        tree = archive(export(s.ws))
        (folder / "tree.tar").write_bytes(tree)
        result = {
            "status": out.status,
            "message": out.message,
            "elapsed": round(time.monotonic() - start, 2),
            "requests": len(meter.calls),
            "usd": sum(c["usd"] for c in meter.calls),
            "live_tables": s.db.query(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ),
            "tree": digest(tree),
            "trace": digest((folder / "trace.json").read_bytes()),
        }
        save(folder / "result.json", result)
        print(key, out.status, result["requests"], round(result["usd"], 5), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--spot", action="store_true")
    args = parser.parse_args()
    base = args.output
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", plan())
        capture(base)
        print(
            "Captured four matched conditions and three harness comparisons", flush=True
        )
        if args.live:
            with ProcessPoolExecutor(
                max_workers=args.workers, mp_context=get_context("spawn")
            ) as pool:
                list(pool.map(partial(execute, base=base), jobs(args.spot)))
            freeze(base / "manifest.json", plan())
            rows = load(base / "ledger.json")
            print(
                len(rows),
                "calls",
                sum(c["usd"] for c in rows),
                "USD",
                sum(c["reserved"] for c in rows),
                "outstanding",
            )


if __name__ == "__main__":
    main()
