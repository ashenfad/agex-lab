"""Replay only the Round 3 pointer with a read-only local changelog."""

import fcntl
import math
from concurrent.futures import ProcessPoolExecutor
from copy import copy
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path

from monkeyfs import VirtualFS
from nontainer import Mount

from . import benchmark
from .interfaces import SharedMeter, digest, freeze
from .pilot import load, restore_files
from .returning import LIMITS, NOTICE, grade, plan, prepare, publication
from .runner import MODELS, PRIMER, Live, save, solve

ROOT = benchmark.ROOT + "/subscriptions"
FILE = "/curator/changelog.md"
LOCAL = "subscriptions" + FILE
REMOTE = "bulletin:changelog.md"


class Changelog(VirtualFS):
    """A single-file volume. Log actual byte reads, excluding stat and ls."""

    def __init__(self, body, events):
        super().__init__()
        self.events = events
        self.makedirs("/curator")
        self.write(FILE, body.encode())

    def record(self, data):
        if data:
            self.events.append(
                {"command": "mount-read", "args": [LOCAL], "bytes": len(data)}
            )

    def read(self, path, offset=0, size=-1):
        data = super().read(path, offset, size)
        self.record(data)
        return data

    def read_many(self, paths):
        files = super().read_many(paths)
        for body in files.values():
            self.record(body)
        return files


def inputs(source, job):
    if job.stage != "resume" or job.arm != "pointer":
        raise ValueError("Expected a returning pointer trial")
    prompt, tree, directory, history = prepare(source, job)
    previous = load(source / job.label / "request.json")
    request = {
        "prompt": prompt,
        "parent": history["current"][1]["run_id"],
        "primer": PRIMER + "\n" + directory.primer,
        "settings": {"max_steps": LIMITS["resume"], "max_tokens": 2048},
    }
    if previous != request or not (source / job.label / "grade.json").exists():
        raise ValueError(f"Original pointer missing or changed for {job.label}")
    directory.notice = NOTICE["pointer"].replace(REMOTE, LOCAL)
    request["primer"] = PRIMER + "\n" + directory.primer
    body = history["bulletin"][0]["changelog.md"].decode()
    mounts = {ROOT: Mount(fs=Changelog(body, directory.events), readonly=True)}
    return request, tree, directory, history, mounts


def perform(source, base, budget, job):
    folder = base / job.label
    folder.mkdir(exist_ok=True, parents=True)
    request, tree, directory, history, mounts = inputs(source, job)
    freeze(folder / "request.json", request)
    if not (folder / "result.json").exists():
        meter = SharedMeter(base, budget, job.model, job.label)
        provider = Live(meter)
        # Give a cold connection more headroom without enabling SDK retries.
        client = provider.model.provider.client
        timeout = copy(client.timeout)
        timeout.connect = 30
        client.timeout = timeout
        result, trace, output = solve(
            provider,
            request["settings"],
            request["prompt"],
            tree,
            directory=directory,
            history=history,
            mounts=mounts,
        )
        save(folder / "trace.json", trace)
        (folder / "tree.tar").write_bytes(benchmark.archive(output))
        save(folder / "events.json", directory.events)
        result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{job.label} stopped: {result['message']}")
    score = grade(job, restore_files(folder)[0])
    save(folder / "grade.json", score)
    print(job.label, result["status"], score["outcome"], flush=True)


def validate(source):
    cfg = load(source / "manifest.json")
    if (
        cfg.get("study") != "returning"
        or cfg["models"] != MODELS
        or cfg["limits"] != LIMITS
    ):
        raise ValueError("Expected the original two-model returning study")
    for package, pin in cfg["packages"].items():
        if version(package) != pin:
            raise ValueError(f"Package changed: {package}")
    for name, pin in cfg["protocol"].items():
        # runner.py gained the optional mount. All project definitions,
        # grading, prompts and original trial logic must still match.
        if (
            name != "runner"
            and digest(Path(__file__).with_name(name + ".py").read_bytes()) != pin
        ):
            raise ValueError(f"Round 3 protocol changed: {name}")
    author = next(m for m, provider in MODELS.items() if provider == cfg["author"])
    starts, curators, followups = plan(MODELS, author)
    parents = load(source / "parents.json")
    for start in starts:
        for name in ("tree.tar", "trace.json"):
            if (
                digest((source / start.label / name).read_bytes())
                != parents[start.label][name]
            ):
                raise ValueError(f"Changed parent {start.label}")
    docs = load(source / "publication.json")
    if publication(restore_files(source / curators[0].label)[0]) != docs:
        raise ValueError("Curator text changed")
    jobs = [job for job in followups if job.arm == "pointer"]
    for job in jobs:
        inputs(source, job)
    return jobs, parents, docs


def run(args):
    source = args.source.resolve()
    base = args.directory.resolve()
    if source == base or source in base.parents or base in source.parents:
        raise ValueError("Choose a separate output directory")
    if not math.isfinite(args.budget) or args.budget <= 0:
        raise ValueError("Budget must be positive and finite")
    jobs, parents, docs = validate(source)
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "study": "mounted-pointer",
                "parents": parents,
                "publication": docs,
                "budget": args.budget,
                "models": MODELS,
                "path": LOCAL,
                "source": digest((source / "manifest.json").read_bytes()),
                "protocol": {
                    k: digest(Path(__file__).with_name(k + ".py").read_bytes())
                    for k in ("mounted", "runner")
                },
            },
        )
        pending = [j for j in jobs if not (base / j.label / "grade.json").exists()]
        if not pending:
            return
        with ProcessPoolExecutor(
            max_workers=args.workers, mp_context=get_context("spawn")
        ) as pool:
            for i in range(0, len(pending), args.workers):
                batch = [
                    pool.submit(perform, source, base, args.budget, j)
                    for j in pending[i : i + args.workers]
                ]
                for future in batch:
                    future.result()
