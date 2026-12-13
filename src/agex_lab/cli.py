"""Local experiment CLI. Live experiments are opt-in. Reports never contact a model."""

import argparse
import fcntl
import json
import math
import subprocess
import tomllib
from pathlib import Path

from . import benchmark as bench
from .pilot import CONDITIONS, load, restore_files, rows, run
from .runner import MODELS, save


def breakdown(grade, prefix):
    if not grade:
        return "-"
    groups = [
        pair for key, pair in grade.get("checks", {}).items() if key.startswith(prefix)
    ]
    if not groups:
        return "-"
    return f"{sum(p for p, _ in groups)}/{sum(t for _, t in groups)}"


def report(base):
    if not (base / "manifest.json").exists():
        raise ValueError(f"No experiment at {base}")
    records = list(rows(base))
    (base / "results.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in records)
    )
    print(
        "Trial                       Status       Reward  Outcome Process Requests   USD     Prior IDs in tools"
    )
    for r in records:
        score = f"{r['grade']['reward']:.3f}" if r["grade"] else "-"
        print(
            f"{r['label']:27} {r['status']:12} {score:>6} {breakdown(r['grade'], 'outcome'):>7} {breakdown(r['grade'], 'process'):>7} {r['requests']:7}    {r['usd']:.5f}  {', '.join(r['mentions'])}"
        )
    control = {}
    for arm in CONDITIONS:
        items = {
            r["label"].split("/")[1]: r["grade"]["passed"]
            for r in records
            if r["label"].startswith(arm + "/") and r["grade"]
        }
        if arm == "isolated":
            control = items
        if not items:
            continue
        keys = items.keys() & control.keys()
        print(f"{arm}: {sum(items.values())}/{len(items)} passed", end="")
        if keys and arm != "isolated":
            wins = sum(items[k] and not control[k] for k in keys)
            losses = sum(control[k] and not items[k] for k in keys)
            both = sum(control[k] and items[k] for k in keys)
            neither = len(keys) - wins - losses - both
            print(
                f" | {len(keys)} pairs vs isolated, {wins} wins, {losses} regressions, "
                f"{both} both passed, {neither} both failed",
                end="",
            )
        print()
    calls = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    print(
        f"{len(calls)} model requests, USD {sum(c['usd'] for c in calls):.5f} estimated incl. {sum(c['reserved'] for c in calls)} unresolved reservations"
    )


def check(config, task_id, grader, executor):
    task = bench.task_dir(config["tasks"][task_id])
    tree = bench.starter(task)
    if executor == "local":
        tree = bench.localize(tree)
    reference = bench.grade(task, tree, reference=True, backend=grader)
    if not reference["passed"]:
        raise RuntimeError(f"Reference solution failed: {reference}")
    initial = bench.grade(task, tree, backend=grader)
    if initial["passed"]:
        raise RuntimeError("Starting tree passed, check the verifier")
    print(
        f"{task_id} starter {initial['reward']:.4f} reference {reference['reward']:.4f}"
    )


def parser():
    p = argparse.ArgumentParser(prog="lab")
    cmds = p.add_subparsers(dest="command", required=True)
    for name in ["prepare", "check", "run", "report", "rescore"]:
        cmd = cmds.add_parser(name)
        if name in ("run", "report", "rescore"):
            cmd.add_argument("directory", type=Path)
        if name in ("prepare", "run", "check"):
            cmd.add_argument(
                "--experiment", type=Path, default=Path("experiments/discovery.toml")
            )
            cmd.add_argument("--grader", choices=["dud", "docker"], default="docker")
        if name in ("run", "check"):
            cmd.add_argument("--executor", choices=["local", "dud"], default="local")
        if name == "check":
            cmd.add_argument("--task", default="E2-LS3-T1")
        if name == "run":
            cmd.add_argument("--model", choices=MODELS, required=True)
            cmd.add_argument("--budget", type=float)
            cmd.add_argument("--families", nargs="+")
            cmd.add_argument(
                "--conditions",
                nargs="+",
                choices=CONDITIONS,
                default=["isolated", "guided"],
            )
            cmd.add_argument(
                "--limit", type=int, help="Maximum number of distinct evaluation tasks"
            )
            cmd.add_argument("--history-only", action="store_true")
    from .interfaces import ARMS, SIZES, SUITES, TRANSFER
    from .scenarios import CASES

    exp = cmds.add_parser("interfaces", help="Run the Round 2 discovery comparison")
    exp.add_argument("directory", type=Path)
    exp.add_argument("--budget", type=float, default=5.0)
    exp.add_argument("--workers", type=int, choices=(1, 2, 3), default=1)
    exp.add_argument("--suites", choices=SUITES, nargs="+", default=["find", "apply"])
    exp.add_argument("--sizes", choices=SIZES, type=int, nargs="+", default=SIZES)
    exp.add_argument("--apply-size", choices=SIZES, type=int, default=40)
    exp.add_argument("--models", choices=MODELS, nargs="+", default=list(MODELS))
    exp.add_argument("--arms", choices=ARMS, nargs="+", default=ARMS)
    exp.add_argument("--cases", choices=[*CASES, *TRANSFER], nargs="+")
    exp.add_argument("--grader", choices=["docker", "dud"], default="docker")
    for model in MODELS:
        exp.add_argument("--" + model + "-history", type=Path)
    stats = cmds.add_parser(
        "interface-report", help="Summarize Round 2 trials without model calls"
    )
    stats.add_argument("directory", type=Path)
    stats.add_argument(
        "--rescore-native",
        action="store_true",
        help="Recheck saved native answers against the current keys and use them in this report",
    )
    study = cmds.add_parser(
        "returning", help="Run the three-phase returning-session study"
    )
    study.add_argument("directory", type=Path)
    study.add_argument("--models", choices=MODELS, nargs="+", default=list(MODELS))
    study.add_argument(
        "--author", choices=MODELS, help="Single curator, defaults to the first model"
    )
    study.add_argument("--workers", type=int, choices=(1, 2, 3), default=1)
    study.add_argument("--budget", type=float, default=4.4)
    study.add_argument("--setup-only", action="store_true")
    cmds.add_parser("returning-report").add_argument("directory", type=Path)
    for name in ("mounted-pointer", "mounted-report"):
        cmd = cmds.add_parser(
            name,
            help="Rerun the Round 3 pointer"
            if name == "mounted-pointer"
            else "Compare mounted and original pointers offline",
        )
        cmd.add_argument("source", type=Path, help="Original returning study")
        cmd.add_argument("directory", type=Path, help="Separate mounted run")
        if name == "mounted-pointer":
            cmd.add_argument("--workers", type=int, choices=(1, 2, 3), default=1)
            cmd.add_argument("--budget", type=float, default=3.90)
    return p


def main():
    args = parser().parse_args()
    try:
        dispatch(args)
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from exc


def check_backends(grader, executor="local"):
    if grader == "docker":
        subprocess.run(
            ["docker", "image", "inspect", bench.IMAGE],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    if "dud" in (executor, grader):
        from importlib.util import find_spec

        if not find_spec("dud"):
            raise RuntimeError("Dud requires uv run --extra dud lab ...")


def dispatch(args):
    if args.command == "mounted-pointer":
        from .mounted import run as mounted

        return mounted(args)
    if args.command == "mounted-report":
        from .mounted_report import summarize

        return summarize(args.source, args.directory)
    if args.command == "returning":
        from .returning import run as returning

        return returning(args)
    if args.command == "returning-report":
        from .returning_report import summarize

        return summarize(args.directory)
    if args.command == "interfaces":
        from .interfaces import run as compare

        if "transfer" in args.suites:
            check_backends(args.grader)
        return compare(args)
    if args.command == "interface-report":
        from .report import summarize

        return summarize(args.directory, rescore_native=args.rescore_native)
    if args.command == "report":
        return report(args.directory)
    if args.command == "rescore":
        base = args.directory
        manifest = load(base / "manifest.json")
        config = manifest["config"]
        bench.verify(config)
        for row in rows(base):
            label = row["label"]
            if label.startswith("describe/") or row["provider_error"]:
                continue
            folder = base / label
            task = bench.task_dir(config["tasks"][folder.name])
            score = bench.grade(
                task, restore_files(folder)[0], backend=manifest["grader"]
            )
            save(folder / "rescore.json", score)
            print(
                label,
                score["reward"],
                "matches" if score == row["grade"] else "differs",
            )
        return
    config = tomllib.loads(args.experiment.read_text())
    if args.command == "prepare":
        bench.prepare(config)
        if args.grader == "docker":
            bench.build_docker()
        print(f"Prepared {len(config['tasks'])} tasks at {config['revision']}")
        return
    bench.verify(config)
    if args.command == "check":
        if args.task not in config["tasks"]:
            raise ValueError("Task not in experiment")
        return check(config, args.task, args.grader, args.executor)
    if args.limit is not None and args.limit <= 0:
        raise ValueError("--limit must be positive")
    if args.budget is not None:
        config["budget"] = args.budget
    if not math.isfinite(config["budget"]) or config["budget"] <= 0:
        raise ValueError("Budget must be positive and finite")
    if args.families:
        unknown = set(args.families) - {k[:-3] for k in config["tasks"]}
        if unknown:
            raise ValueError(f"Unknown families: {unknown}")
        config["tasks"] = {
            k: v for k, v in config["tasks"].items() if k[:-3] in args.families
        }
    check_backends(args.grader, args.executor)
    args.directory.mkdir(exist_ok=True, parents=True)
    with (args.directory / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(
            args.directory,
            config,
            args.model,
            args.executor,
            args.grader,
            args.conditions,
            args.limit,
            args.history_only,
        )
        report(args.directory)
