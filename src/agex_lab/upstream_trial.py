"""Round 16. Restore the original conversations and vary only the bulletin."""

import argparse
import fcntl
import json
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from . import advertising_trial, ergonomics
from .benchmark import ROOT, archive
from .commons import protocol
from .ergonomics import Meter
from .interfaces import digest, freeze
from .pilot import load
from .runner import Agent, Live, Settings, ToolCall, dump_run, export_tree, save
from .upstream import jobs, preflight, reopened, setup

TARGET = 2.0
CONFIG = advertising_trial.CONFIG


def manifest(source):
    parent = load(source / "manifest.json")
    if digest_json(parent) != digest_json(advertising_trial.manifest()):
        raise ValueError("Round 15 stack or fixtures changed")
    return {
        "study": "upstream",
        "jobs": jobs(),
        "settings": CONFIG,
        "target": TARGET,
        "models": parent["models"],
        "sdk": parent["sdk"],
        "versions": parent["versions"],
        "code": parent["code"]
        | protocol(["upstream", "upstream_trial", "advertising_report"]),
        "source": {
            p: digest((source / p).read_bytes())
            for p in ("manifest.json", "author.json", "consumer.json")
        },
    }


def request(spec):
    return {
        "primer": spec["primer"],
        "prompt": spec["prompt"],
        "sid": spec["sid"],
        "files": digest(archive(spec["files"])),
        "trace": digest_json(spec["trace"]),
        "peers": {
            sid: digest(archive(tree)) for sid, (tree, _) in spec["peers"].items()
        },
    }


def digest_json(data):
    return digest(json.dumps(data, sort_keys=True).encode())


def conduct(provider, spec, folder):
    agent = Agent(
        provider,
        primer=spec["primer"],
        max_steps=CONFIG["max_steps"],
        settings=Settings(max_tokens=CONFIG["max_tokens"], extra={"timeout": 90}),
    )
    with reopened(spec) as (ws, view, meta), closing(agent.session(ws)) as session:
        prior = [r.run_id for r in session.runs]
        if prior != ([spec["trace"]["run_id"]] if spec["trace"] else []):
            raise ValueError("Unexpected prior conversation")
        start = time.monotonic()
        outcome = session.say(spec["prompt"])
        elapsed = time.monotonic() - start
        run = session.runs[-1]
        if run.run_id in prior or outcome.status == "interrupted" or provider.failure:
            raise RuntimeError(
                f"{provider.meter.key}: {provider.failure} {outcome.message}"
            )
        save(folder / "trace.json", dump_run(run))
        data = archive(export_tree(ws, [*view.mounts, f"{ROOT}/libs"]))
        (folder / "tree.tar").write_bytes(data)
        calls = provider.meter.calls
        result = {
            "prior": prior,
            "upstream": meta,
            "status": outcome.status,
            "elapsed": round(elapsed, 2),
            "requests": len(calls),
            "usd": sum(c["usd"] for c in calls),
            "actions": sum(
                isinstance(p, ToolCall) for m in run.messages for p in m.parts
            ),
            "tree": digest(data),
            "trace": digest((folder / "trace.json").read_bytes()),
        }
        save(folder / "result.json", result)
        return result


def execute(job, *, base, source):
    key = "/".join(job)
    folder = base / key
    if (folder / "result.json").exists():
        return
    spec = setup(source, job)
    freeze(folder / "request.json", request(spec))
    meter = Meter(base, job[0], key)
    provider = Live(meter)
    client = provider.model.provider.client
    timeout = copy(client.timeout)
    timeout.connect = 30
    client.timeout = timeout
    with patch.object(ergonomics, "TARGET", TARGET):
        r = conduct(provider, spec, folder)
    print(key, r["status"], r["requests"], round(r["usd"], 5), flush=True)


def verify(source, base):
    ledger = load(base / "ledger.json")
    if any(c["reserved"] for c in ledger):
        raise ValueError("Unsettled calls")
    hashes = {}
    total = 0
    for job in jobs():
        key = "/".join(job)
        folder = base / key
        spec = setup(source, job)
        freeze(folder / "request.json", request(spec))
        r = load(folder / "result.json")
        calls = [c for c in ledger if c["label"] == key]
        if (
            not calls
            or r["requests"] != len(calls)
            or r["usd"] != sum(c["usd"] for c in calls)
            or r["prior"] != ([spec["trace"]["run_id"]] if spec["trace"] else [])
            or r["tree"] != digest((folder / "tree.tar").read_bytes())
            or r["trace"] != digest((folder / "trace.json").read_bytes())
        ):
            raise ValueError(f"Changed costs, parent or files for {key}")
        hashes[key] = digest((folder / "result.json").read_bytes())
        total += len(calls)
    if total != len(ledger):
        raise ValueError("Unmatched costs")
    freeze(base / "results.json", hashes)


def run(source, base, workers, live):
    if source == base or source in base.parents or base in source.parents:
        raise ValueError("Use separate source and output directories")
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", manifest(source))
        for stage in advertising_trial.STAGES:
            advertising_trial.verify(source, stage)
        data = archive(preflight(source))
        archive_path = base / "fixed-provider.tar"
        if not archive_path.exists():
            archive_path.write_bytes(data)
        if archive_path.read_bytes() != data:
            raise ValueError("Changed upstream repair")
        for job in jobs():
            folder = base.joinpath(*job)
            folder.mkdir(parents=True, exist_ok=True)
            freeze(folder / "request.json", request(setup(source, job)))
        print("Preflight passed", len(jobs()), "trials", flush=True)
        if live:
            if (base / "ledger.json").exists():
                for row in load(base / "ledger.json"):
                    if (
                        row["reserved"]
                        or not (base / row["label"] / "result.json").exists()
                    ):
                        raise ValueError("Inspect unfinished calls before resuming")
            with ProcessPoolExecutor(
                max_workers=workers, mp_context=get_context("spawn")
            ) as pool:
                list(pool.map(partial(execute, base=base, source=source), jobs()))
        if (base / "ledger.json").exists():
            verify(source, base)
        freeze(base / "manifest.json", manifest(source))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.source.resolve(), args.output.resolve(), args.workers, args.live)
