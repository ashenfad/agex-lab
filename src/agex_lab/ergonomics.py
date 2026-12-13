"""Round 7. Match the guided Round 6 tasks against the local editable stack."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from dataclasses import asdict
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

import nontainer
import sandtrap
import termish
from genai_prices import Usage, calc_price

from .benchmark import archive
from .commons import TARGET, protocol
from .discovery import request
from .integration import jobs, prepare
from .interfaces import digest, freeze
from .pilot import load, restore_files
from .runner import MODELS, Live, save, solve
from .scenarios import CASES, grade_native
from .vendor_trial import grade

EXTRA = {"sonnet": "anthropic:claude-sonnet-5-5", "sol": "openai-responses:gpt-6.1-sol"}
SPECS = MODELS | EXTRA
SPOT = [
    ("find", "compose", "40", "command"),
    ("find", "negative", "200", "command"),
    ("install", "postage", "managed"),
    ("update", "postage", "managed"),
]


def matched(stage):
    return jobs(stage) + [
        (model, *args) for name, *args in SPOT if name == stage for model in EXTRA
    ]


def sdk():
    """Package versions alone cannot identify local edits."""
    return {
        lib.__name__: digest(
            "".join(
                f"{p.relative_to(root)} {digest(p.read_bytes())}\n"
                for p in sorted(root.rglob("*.py"))
            ).encode()
        )
        for lib in (nontainer, termish, sandtrap)
        for root in [Path(lib.__file__).parent]
    }


class Meter:
    """One shared estimated spending target. Keep unreported usage reserved."""

    def __init__(self, base, model, key):
        self.path = base / "ledger.json"
        self.model = model
        self.key = key
        self.calls = []

    def reserve(self, max_output):
        with self.path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            rows = load(self.path) if self.path.exists() else []
            if sum(row["usd"] for row in rows) >= TARGET:
                raise RuntimeError("Round 7 spending target reached")
            self.index = len(rows)
            rows.append(
                {
                    "label": self.key,
                    "reserved": True,
                    "usd": 0.2 if self.model in EXTRA else 0.05,
                }
            )
            save(self.path, rows)

    def settle(self, usage):
        if not usage or not usage.input_tokens:
            return
        data = asdict(usage)
        price = calc_price(Usage(**data), SPECS[self.model].split(":")[1])
        with self.path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            rows = load(self.path)
            row = rows[self.index]
            if row["label"] != self.key or not row["reserved"]:
                raise RuntimeError("Ledger changed")
            row.update(usd=float(price.total_price), reserved=False, **data)
            save(self.path, rows)
            self.calls.append(row)


def execute(job, *, base, stage, guided, spot):
    key = "/".join((stage, *job))
    folder = base / key
    folder.mkdir(parents=True, exist_ok=True)
    kw, expected = prepare(base, stage, job)
    kw["primer"] = kw["primer"].replace(
        "Use terminal for shell commands and run_python for Python.",
        "Run scripts with python FILE.py in the terminal. Use run_python for inline Python.",
    )
    before = load((guided if job[0] in MODELS else spot) / key / "request.json")
    current = request(kw, expected)
    if current != {**before, "primer": current["primer"]}:
        raise ValueError(f"Changed task {key}")
    freeze(folder / "request.json", current)
    if not (folder / "result.json").exists():
        meter = Meter(base, job[0], key)
        # Only the provider constructor needs the longer model list.
        with patch.dict(MODELS, EXTRA):
            provider = Live(meter)
        client = provider.model.provider.client
        timeout = copy(client.timeout)
        timeout.connect = 30
        client.timeout = timeout
        result, trace, tree = solve(provider, **kw)
        save(folder / "trace.json", trace)
        (folder / "tree.tar").write_bytes(archive(tree))
        result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{key} stopped: {result['message']}")
    tree, trace = restore_files(folder)
    score = (
        grade_native(CASES[job[1]], expected, True, trace, tree)
        if stage == "find"
        else grade(stage, job, tree)
    )
    freeze(folder / "grade.json", score)
    print(key, result["status"], score["passed"], flush=True)


def run(guided, spot, base, workers):
    if any(
        source == base or source in base.parents or base in source.parents
        for source in (guided, spot)
    ):
        raise ValueError("Use a separate output directory")
    if (
        load(guided / "manifest.json")["models"] != MODELS
        or load(spot / "manifest.json")["models"] != EXTRA
    ):
        raise ValueError("Expected the Round 6 guided and Sonnet/Sol baselines")
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = {
            "study": "ergonomics",
            "models": SPECS,
            "sdk": sdk(),
            "target": TARGET,
            "code": protocol(
                [
                    "ergonomics",
                    "integration",
                    "runner",
                    "discovery",
                    "vendor_trial",
                    "commons_view",
                    "scenarios",
                ]
            ),
        }
        freeze(base / "manifest.json", manifest)
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for stage in ("install", "update", "find"):
                if stage == "update":
                    freeze(
                        base / "parents.json",
                        {
                            "/".join(job): [
                                digest(
                                    (base / "install" / Path(*job) / name).read_bytes()
                                )
                                for name in ("trace.json", "tree.tar")
                            ]
                            for job in matched(stage)
                        },
                    )
                task = partial(
                    execute, base=base, stage=stage, guided=guided, spot=spot
                )
                list(pool.map(task, matched(stage)))
        if manifest["sdk"] != sdk():
            raise ValueError(
                "SDK source changed during study. Check the changes before interpreting results."
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guided", type=Path)
    parser.add_argument("spot", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    run(args.guided.resolve(), args.spot.resolve(), args.output.resolve(), args.workers)
