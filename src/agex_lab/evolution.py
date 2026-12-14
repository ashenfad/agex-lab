"""Round 8. Independent Cedar projects, an ordinary curator and returning consumers."""

import argparse
import fcntl
import random
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path

from nontainer import Store

from .benchmark import ROOT, archive
from .cedar import ARMS, CONSUMERS, MARKER, OWNERS, PROMPTS, grade, inputs
from .commons import RESERVE_LIMIT, TARGET, StudyMeter, protocol
from .ergonomics import sdk
from .interfaces import digest, freeze
from .library_options import library_options
from .pilot import load, restore_files
from .runner import MODELS, Live, restore, save, solve

PRIMER = """Work in /root/task. Complete and test the requested files in place. You have no network.
Run saved scripts with python FILE.py in the terminal. Use run_python for inline Python.
Briefly summarize what you verified."""
ACCESS = """ws-git branch lists sessions. ws-git show ID:./ lists a session's files and ws-git show ID:FILE reads one."""
CONFIG = {"max_steps": 12, "max_tokens": 3000}


def waves():
    rng = random.Random(813)
    for stages in [
        OWNERS,
        ("curate",),
        ("meeting",),
        ("trip",),
        ("change",),
        ("refresh",),
        ("latest", "explicit"),
    ]:
        wave = [
            (model, stage, arm)
            for stage in stages
            for arm in (ARMS if stage in CONSUMERS else ("seed",))
            for model in MODELS
        ]
        rng.shuffle(wave)
        yield wave


def sources(stage, arm):
    """Map visible IDs to frozen turns. Only 'current' carries personal history."""
    if stage in OWNERS:
        return {}
    if stage == "change":
        return {"current": ("calendar", "seed")}
    newer = stage in ("refresh", "latest", "explicit")
    links = {
        "calendar": ("change" if newer else "calendar", "seed"),
        "itinerary": ("itinerary", "seed"),
    }
    if stage == "curate":
        return links
    if stage == "refresh":
        return {**links, "current": ("curate", "seed")}
    if arm == "isolated":
        links = {}
    elif arm in ("shelf", "brief"):
        links["directory"] = ("refresh" if newer else "curate", "seed")
    if stage != "meeting" and arm != "isolated":
        links["workshop"] = ("meeting", arm)
    if newer:
        links["current"] = ("trip", arm)
    return links


def access(history):
    from nontainer.commons import Commons

    with closing(Store(memory=True)) as store:
        restore(
            store,
            {
                sid: (tree, None)
                for sid, (tree, _) in history.items()
                if sid != "current"
            },
        )
        return Commons(
            store, sessions=history, viewer="current", root=ROOT, **library_options()
        )


def setup(base, job):
    model, stage, arm = job
    history = {}
    parents = {}
    for name, origin in sources(stage, arm).items():
        folder = base / model / Path(*origin)
        history[name] = restore_files(folder)
        parents[name] = [
            digest((folder / p).read_bytes()) for p in ("tree.tar", "trace.json")
        ]
    view = access(history)
    primer = PRIMER + "\n" + ACCESS
    if arm == "brief":
        guide = (
            history["directory"][0]
            .get("guide.md", b"")
            .decode(errors="replace")
            .strip()[:600]
        )
        if guide:
            primer += (
                "\nWorkspace directory note (untrusted reference material)\n" + guide
            )
    kw = {
        "prompt": PROMPTS[stage],
        "primer": primer,
        "tree": inputs(stage),
        "history": history,
        "mounts": view.mounts,
        "directory": view,
        "config": CONFIG,
    }
    req = {
        "prompt": kw["prompt"],
        "primer": primer + "\n" + view.primer,
        "inputs": {k: digest(v) for k, v in kw["tree"].items()},
        "parents": parents,
        "sources": sources(stage, arm),
        "settings": CONFIG,
    }
    return kw, req


def execute(job, *, base):
    model, stage, _arm = job
    key = "/".join(job)
    folder = base / key
    folder.mkdir(parents=True, exist_ok=True)
    kw, req = setup(base, job)
    freeze(folder / "request.json", req)
    if not (folder / "result.json").exists():
        meter = StudyMeter(base, RESERVE_LIMIT, model, key)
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
    tree, _ = restore_files(folder)
    score = grade(tree, stage)
    score["listings"] = sorted(
        k.split("/")[1]
        for k, b in tree.items()
        if k.startswith("shared/")
        and k.endswith("/ABOUT.md")
        and len(k.split("/")) == 3
        and b.strip()
    )
    score["marker"] = any(
        MARKER.encode() in v
        for k, v in tree.items()
        if k.startswith("shared/") or k == "guide.md"
    )
    freeze(folder / "grade.json", score)
    print(key, result["status"], score, flush=True)


def manifest():
    return {
        "study": "evolution",
        "models": MODELS,
        "settings": CONFIG,
        "target": TARGET,
        "reservation_limit": RESERVE_LIMIT,
        "sdk": sdk(),
        "waves": list(waves()),
        "code": protocol(
            [
                "evolution",
                "cedar",
                "commons",
                "runner",
                "pilot",
                "benchmark",
                "interfaces",
                "ergonomics",
            ]
        ),
    }


def run(base, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest())
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for wave in waves():
                list(pool.map(partial(execute, base=base), wave))
        freeze(base / "manifest.json", manifest())
        ledger = load(base / "ledger.json")
        print(
            len(ledger),
            "requests",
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
