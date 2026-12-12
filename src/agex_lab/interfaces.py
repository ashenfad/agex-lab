"""Round 2. Paired fresh sessions with one budget shared by all providers."""

import fcntl
import hashlib
import json
import math
import random
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path

from . import benchmark as bench
from .directory import Directory
from .pilot import load, restore_files, split
from .runner import MODELS, PRIMER, Live, Meter, save, solve
from .scenarios import CASES, Project, catalog, grade_native, native_prompt

ARMS = ("isolated", "short", "rich", "search")
SIZES = (8, 40, 200)
SUITES = ("find", "apply", "transfer")
TRANSFER = ("E2-LS3-T5", "E6-LS4-T5")
FINDER = "Use terminal for shell commands. You have no network. Return your selection directly in the final reply."
SETTINGS = {"find": (6, 1024), "apply": (10, 2048), "transfer": (15, 4096)}


class SharedMeter:
    """Serialize ledger mutations, leaving provider I/O outside the lock."""

    def __init__(self, base, budget, model, label):
        self.path = base / "ledger.json"
        self.budget = budget
        self.model = model
        self.label = label
        self.calls = []

    def reserve(self, max_output):
        with self.path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            meter = Meter(self.path, self.budget, self.model, self.label)
            meter.reserve(max_output)
            self.index = len(meter.calls) - 1
            self.calls.append(meter.calls[-1])

    def settle(self, usage):
        with self.path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            meter = Meter(self.path, self.budget, self.model, self.label)
            if meter.calls[self.index]["label"] != self.label:
                raise RuntimeError("Reservation mismatch")
            meter.settle(usage, index=self.index)
            self.calls[-1] = meter.calls[self.index]


@dataclass(frozen=True)
class Trial:
    model: str
    suite: str
    case: str
    size: int
    arm: str

    @property
    def label(self):
        return f"{self.suite}/{self.model}/{self.case}/{self.size}/{self.arm}"


def plan(args):
    rng = random.Random(113)
    for suite in args.suites:
        cases = list(TRANSFER if suite == "transfer" else CASES)
        if args.cases:
            cases = [k for k in cases if k in args.cases]
        sizes = {"find": args.sizes, "apply": [args.apply_size], "transfer": [6]}[suite]
        for size in sizes:
            for case in cases:
                for model in args.models:
                    arms = list(args.arms)
                    rng.shuffle(arms)
                    for arm in arms:
                        if suite == "find" and arm == "isolated":
                            continue
                        yield Trial(model, suite, case, size, arm)


def transfer_inputs(base, model):
    """Reuse the two development families. Never mount grade files or evaluation work."""
    manifest = load(base / "manifest.json")
    config = manifest["config"]
    if manifest["model"] != MODELS[model] or manifest["executor"] != "local":
        raise ValueError("Use the same model and local executor for history")
    train, _ = split(config)
    if set(train) != {
        prefix + str(i) for prefix in ("E2-LS3-T", "E6-LS4-T") for i in (1, 2, 3)
    }:
        raise ValueError("Expected only the two development families E2-LS3 and E6-LS4")
    descriptions = {}
    for idx in range(2):
        files, _ = restore_files(base / "describe" / str(idx))
        descriptions.update(json.loads(files["catalog.json"]))
    history = {}
    projects = {}
    for key, name in train.items():
        tree, trace = restore_files(base / "history" / key)
        history[name] = (tree, trace)
        if key.startswith("E2"):
            entry = "solution.py"
            keywords = (
                "pagination API "
                + ("offset", "cursor", "concurrent inserts")[int(key[-1]) - 1]
            )
        else:
            entry = "scheduling_policy.py"
            keywords = (
                "calendar scheduling "
                + ("timezone", "preferences", "buffers")[int(key[-1]) - 1]
            )
        projects[name] = Project(
            " ".join(descriptions[name].split()),
            keywords,
            entry,
            "",
            "Related files: "
            + ", ".join(sorted(p for p in tree if p.endswith(".py") and p != entry)),
        )
    return config, history, projects


def inputs(trial, source):
    if trial.suite == "transfer":
        cfg, history, projects = transfer_inputs(source, trial.model)
        task = bench.task_dir(cfg["tasks"][trial.case])
        tree = bench.localize(bench.starter(task))
        prompt = bench.instruction(task)
        return projects, history, tree, prompt, None, task
    projects, expected = catalog(trial.case, trial.size)
    history = {name: ({p.entry: p.body.encode()}, None) for name, p in projects.items()}
    case = CASES[trial.case]
    tree = {k: v.encode() for k, v in case.files.items()}
    return (
        projects,
        history,
        tree,
        native_prompt(case, trial.suite == "find"),
        expected,
        None,
    )


def execute(trial, base, budget, source, grader):
    folder = base / trial.label
    folder.mkdir(parents=True, exist_ok=True)
    projects, history, tree, prompt, expected, task = inputs(trial, source)
    directory = None
    if trial.arm == "isolated":
        history = {}
    else:
        directory = Directory(trial.arm, projects)
    steps, tokens = SETTINGS[trial.suite]
    config = {"max_steps": steps, "max_tokens": tokens}
    primer = FINDER if trial.suite == "find" else PRIMER
    request = {
        "prompt": prompt,
        "primer": primer + ("\n" + directory.primer if directory else ""),
        "settings": config,
        "expected_ids": expected,
        "catalog": directory.rows if directory else [],
    }
    if not (folder / "result.json").exists():
        save(folder / "request.json", request)
        meter = SharedMeter(base, budget, trial.model, trial.label)
        result, trace, output = solve(
            Live(meter),
            config,
            prompt,
            tree,
            history=history,
            directory=directory,
            primer=primer,
        )
        save(folder / "trace.json", trace)
        (folder / "tree.tar").write_bytes(bench.archive(output))
        save(folder / "events.json", directory.events if directory else [])
        result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{trial.label} stopped: {result['message']}")
    if not (folder / "grade.json").exists():
        output, trace = restore_files(folder)
        if task:
            # A single local VM or container at a time.
            with (base / "grader.lock").open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                grade = bench.grade(task, output, backend=grader)
        else:
            grade = grade_native(
                CASES[trial.case], expected, trial.suite == "find", trace, output
            )
        save(folder / "grade.json", grade)
    print(
        trial.label, result["status"], load(folder / "grade.json")["passed"], flush=True
    )


def freeze(path, data):
    if path.exists():
        if load(path) != json.loads(json.dumps(data)):
            raise ValueError(f"{path} changed. Use a new run directory.")
    else:
        save(path, data)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def run(args):
    base = args.directory
    if not math.isfinite(args.budget) or args.budget <= 0:
        raise ValueError("Budget must be positive and finite")
    trials = list(dict.fromkeys(plan(args)))
    if not trials:
        raise ValueError("No trials selected")
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "budget": args.budget,
                "seed": 113,
                "models": MODELS,
                "limits": SETTINGS,
                "packages": {
                    p: version(p)
                    for p in (
                        "agex",
                        "nontainer",
                        "termish",
                        "sandtrap",
                        "pydantic-ai-slim",
                    )
                },
                "protocol": {
                    p.name: digest(p.read_bytes())
                    for p in Path(__file__).parent.glob("*.py")
                    if p.name not in ("cli.py", "report.py")
                },
            },
        )
        sources = {m: getattr(args, m + "_history") for m in args.models}
        if "transfer" in args.suites:
            for m, source in sources.items():
                if not source:
                    raise ValueError(f"Provide --{m}-history for transfer")
                cfg, history, projects = transfer_inputs(source, m)
                bench.verify(cfg)
                freeze(
                    base / f"history-{m}.json",
                    {
                        "config": cfg,
                        "grader": args.grader,
                        "files": {
                            k: digest(bench.archive(t)) for k, (t, _) in history.items()
                        },
                        "traces": {
                            k: digest(json.dumps(t).encode())
                            for k, (_, t) in history.items()
                        },
                        "catalog": Directory("rich", projects).rows,
                    },
                )
        pending = [t for t in trials if not (base / t.label / "grade.json").exists()]
        print(len(pending), "pending of", len(trials), flush=True)
        if not pending:
            return
        with ProcessPoolExecutor(
            max_workers=args.workers, mp_context=get_context("spawn")
        ) as pool:
            jobs = set()
            while pending or jobs:
                while pending and len(jobs) < args.workers:
                    t = pending.pop(0)
                    jobs.add(
                        pool.submit(
                            execute, t, base, args.budget, sources[t.model], args.grader
                        )
                    )
                done, jobs = wait(jobs, return_when=FIRST_COMPLETED)
                for job in done:
                    job.result()
