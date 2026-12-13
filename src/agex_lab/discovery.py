"""Round 5. Compare three views of the same Round 4 contributions."""

import argparse
import fcntl
import json
import random
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from copy import copy
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path

from termish import CommandResult

from .benchmark import archive
from .commons import RESERVE_LIMIT, TARGET, StudyMeter, protocol
from .commons_view import MOUNT, Access, controlled
from .directory import ranked
from .interfaces import FINDER, SETTINGS, digest, freeze
from .pilot import load, restore_files
from .runner import MODELS, Live, save, solve
from .scenarios import CASES, grade_native, native_prompt

HELP = """ws-commons ls [--json] lists contributions by name, session ID and summary.
ws-commons search WORDS... [--json] ranks up to ten keyword matches.
ws-commons info NAME [--json] describes one contribution."""
EXTRA = {
    "header": "Each ABOUT.md also starts with the contribution name, session ID and revision.",
    "tsv": "The root file /commons/INDEX.tsv lists name, session ID and summary, tab-separated.",
    "command": HELP,
}


def revision(files):
    """Digest only the contributed files, independent of the rendered name."""
    return digest(
        json.dumps({k: digest(v) for k, v in files.items()}, sort_keys=True).encode()
    )


class Discovery(Access):
    def __init__(self, arm, projects, trees):
        super().__init__("commons", projects, trees)
        self.variant = arm
        fs = self.mounts[MOUNT].fs
        rows = {r["id"]: r for r in self.rows}
        for name, origin in fs.sources.items():
            sid = origin["session"]
            rows[sid]["name"] = name
            if arm == "header":
                path = f"/{name}/ABOUT.md"
                pre = f"---\nname: {name}\nsession: {sid}\nrevision: {revision(trees[sid])[:12]}\n---\n"
                fs.write(path, pre.encode() + trees[sid][origin["path"] + "/ABOUT.md"])
        if arm == "tsv":
            fs.write("/INDEX.tsv", "".join(short(r) + "\n" for r in self.rows).encode())

    @property
    def primer(self):
        return super().primer + "\n" + EXTRA[self.variant]

    def register(self, ws):
        super().register(ws)
        if self.variant == "command":
            ws.runtime.register_command("ws-commons", self.lookup, rebind=self.register)

    def lookup(self, ctx):
        args = list(ctx.args)
        event = {"command": "ws-commons", "args": args.copy()}
        self.events.append(event)
        as_json = "--json" in args
        if as_json:
            args.remove("--json")
        if args in ([], ["--help"], ["help"]):
            ctx.stdout.write(HELP + "\n")
            return
        if args == ["ls"]:
            rows = self.rows
        elif len(args) > 1 and args[0] == "search":
            rows = ranked(self.rows, " ".join(args[1:]))[:10]
        elif len(args) == 2 and args[0] == "info":
            rows = [r for r in self.rows if args[1] in (r["name"], r["id"])]
            if not rows:
                event["error"] = "unknown contribution"
                return CommandResult(exit_code=1, stderr="Unknown contribution")
        else:
            event["error"] = "usage"
            return CommandResult(exit_code=2, stderr=HELP)
        event["results"] = [r["id"] for r in rows]
        if as_json:
            ctx.stdout.write(json.dumps(rows[0] if args[0] == "info" else rows) + "\n")
        else:
            for row in rows:
                line = short(row)
                if args[0] != "ls":
                    line += (
                        " | "
                        + " ".join(row["keywords"])
                        + " | "
                        + row["entry"]
                        + " | "
                        + row["usage"]
                    )
                ctx.stdout.write(line + "\n")


def short(r):
    return f"{r['name']}\t{r['id']}\t{r['summary']}"


def trials():
    rng = random.Random(113)
    for size in (8, 40, 200):
        for case in CASES:
            for model in MODELS:
                variants = list(EXTRA)
                rng.shuffle(variants)
                for arm in variants:
                    yield model, case, str(size), arm


def baseline(source, job):
    model, case, size, _ = job
    return source / "find" / model / case / size / "commons"


def validate(source):
    cfg = load(source / "manifest.json")
    if cfg["study"] != "commons" or cfg["models"] != MODELS:
        raise ValueError("Expected the Round 4 study")
    for pins in (cfg["protocol"], load(source / "consumer.json")):
        if protocol(pins) != pins:
            raise ValueError("Round 4 code changed")
    if any(version(k) != v for k, v in cfg["packages"].items()):
        raise ValueError("Round 4 dependencies changed")
    captured = {}
    for job in trials():
        folder = baseline(source, job)
        key = str(folder.relative_to(source))
        if key not in captured:
            captured[key] = {
                n: digest((folder / n).read_bytes())
                for n in (
                    "request.json",
                    "trace.json",
                    "result.json",
                    "grade.json",
                    "events.json",
                    "tree.tar",
                )
            }
    return {"inputs": captured, "environment": cfg}


def inputs(source, job):
    _, case, size, arm = job
    projects, trees, expected = controlled(case, int(size))
    access = Discovery(arm, projects, trees)
    fixture = CASES[case]
    steps, tokens = SETTINGS["find"]
    return {
        "directory": access,
        "mounts": access.mounts,
        "primer": FINDER,
        "prompt": native_prompt(fixture, True),
        "config": {"max_steps": steps, "max_tokens": tokens},
        "history": {k: (v, None) for k, v in trees.items()},
        "tree": {k: v.encode() for k, v in fixture.files.items()},
    }, expected


def request(kw, expected):
    return {
        "prompt": kw["prompt"],
        "settings": kw["config"],
        "expected": expected,
        "primer": kw["primer"] + "\n" + kw["directory"].primer,
        "inputs": {k: digest(v) for k, v in kw["tree"].items()},
    }


def matched(source, job):
    original = load(baseline(source, job) / "request.json")
    return {**original, "primer": original["primer"] + "\n" + EXTRA[job[-1]]}


def execute(source, base, stage, job):
    key = "/".join((stage, *job))
    folder = base / key
    folder.mkdir(parents=True, exist_ok=True)
    if stage == "find":
        kw, expected = inputs(source, job)
        if request(kw, expected) != matched(source, job):
            raise ValueError(f"Changed Round 4 inputs for {key}")
    else:
        from .vendor_trial import setup

        kw, expected = setup(base, stage, job)
    freeze(folder / "request.json", request(kw, expected))
    if not (folder / "result.json").exists():
        meter = StudyMeter(base, RESERVE_LIMIT, job[0], key)
        provider = Live(meter)
        client = provider.model.provider.client
        timeout = copy(client.timeout)
        timeout.connect = 30
        client.timeout = timeout
        result, trace, tree = solve(provider, **kw)
        save(folder / "trace.json", trace)
        (folder / "tree.tar").write_bytes(archive(tree))
        save(folder / "events.json", kw["directory"].events)
        result.update(requests=len(meter.calls), usd=sum(c["usd"] for c in meter.calls))
        save(folder / "result.json", result)
    result = load(folder / "result.json")
    if result["provider_error"] or result["status"] == "interrupted":
        raise RuntimeError(f"{key} stopped: {result['message']}")
    tree, trace = restore_files(folder)
    if stage == "find":
        score = grade_native(CASES[job[1]], expected, True, trace, tree)
    else:
        from .vendor_trial import grade

        score = grade(stage, job, tree)
    freeze(folder / "grade.json", score)
    print(key, result["status"], score["passed"], flush=True)


def run(source, base, stage, workers):
    source, base = source.resolve(), base.resolve()
    if source == base or base in source.parents or source in base.parents:
        raise ValueError("Choose a separate output directory")
    previous = validate(source)
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "baseline": previous,
                "study": "discovery",
                "target": TARGET,
                "reservation_limit": RESERVE_LIMIT,
                "code": protocol(["discovery", "commons_view", "directory"]),
            },
        )
        if stage == "find":
            queue = list(trials())
        else:
            from .vendor_trial import plan

            freeze(base / "vendor.json", protocol(["vendor_trial"]))
            queue = plan(base, stage)
        queue = [
            j for j in queue if not (base / stage / Path(*j) / "grade.json").exists()
        ]
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            pending = set()
            while queue or pending:
                while queue and len(pending) < workers:
                    pending.add(pool.submit(execute, source, base, stage, queue.pop(0)))
                done, pending = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    future.result()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stage", choices=("find", "install", "update", "report"))
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    if args.stage == "report":
        from .discovery_report import report

        report(args.source, args.output)
    else:
        run(args.source, args.output, args.stage, args.workers)


if __name__ == "__main__":
    main()
