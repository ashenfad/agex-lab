"""Round 21. Four consecutive sessions, then matched branches with controlled listings."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.providers.scripted import ScriptedProvider
from nontainer.adapters.tools import Toolset
from nontainer.conformance.corpus import says

from . import ergonomics
from .benchmark import archive, unpack
from .commons import protocol
from .ergonomics import EXTRA, SPECS, Meter, sdk
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Agent, Live, Settings, dump_run, export_tree, save
from .workplace import ARMS, OWNERS, REFERENCE, ROLES, offer, prompt
from .workplace_services import PRIMER, Lab, offered

TARGET = 4.0
LIMITS = {"max_tokens": 16_000, "max_steps": 16}
PILOT = ("luna", "sonnet")
ORDER = ("staffing", "analytics", "inventory", "dashboard")


def jobs():
    for role in ORDER:
        yield [(model, "organic", role) for model in PILOT]
    for role in ("analytics", "dashboard"):
        yield [
            (model, arm, role)
            for model in PILOT
            for arm in (ARMS if model == "luna" else reversed(ARMS))
        ]


def tree_at(folder):
    data = (folder / "tree.tar").read_bytes()
    if digest(data) != load(folder / "result.json")["tree"]:
        raise ValueError("Changed checkpoint")
    return unpack(data)


def setup(lab, folder, arm, role):
    """Branch after each producer. Never repair a missing listing in the organic arm."""
    parents = {}
    for prior in ORDER[: ORDER.index(role)]:
        source = folder / "organic" / prior
        tree = tree_at(source)
        result = load(source / "result.json")
        if prior in OWNERS and arm != "organic":
            if not result["imports"]:
                tree = {"app/api/records.py": REFERENCE}
            tree = {
                k: v for k, v in tree.items() if not k.startswith("shared/")
            } | offer(prior, arm)
        if prior in OWNERS and arm == "organic" and not result["imports"]:
            lab.seed(prior, tree)
        else:
            lab.add(prior, tree)
        parents[prior] = digest(archive(tree))
    return parents


def conduct(lab, role, provider, folder=None):
    with lab.session(role) as (ws, _, mounts, primer):
        tools = Toolset(ws)
        agent = Agent(
            provider,
            primer=PRIMER + "\n" + primer,
            max_steps=LIMITS["max_steps"],
            settings=Settings(max_tokens=LIMITS["max_tokens"], extra={"timeout": 90}),
        )
        with closing(agent.session(ws, toolset=tools)) as s:
            if folder:
                save(
                    folder / "request.json",
                    {
                        "prompt": prompt(role),
                        "system": s._system().text,
                        "tools": {t.name: t.description for t in tools.tools()},
                    },
                )
            out = s.say(prompt(role))
            trace = dump_run(s.runs[-1])
            tree = export_tree(ws, mounts)
            return trace, tree, out.status


def execute(job, *, base):
    model, arm, role = job
    label = "/".join(job)
    folder = base / label
    folder.mkdir(parents=True, exist_ok=True)
    meter = Meter(base, model, label)
    with Lab() as lab:
        parents = setup(lab, base / model, arm, role)
        with patch.dict(MODELS, EXTRA):
            provider = Live(meter)
        with patch.object(ergonomics, "TARGET", TARGET):
            trace, tree, status = conduct(lab, role, provider, folder)
        save(folder / "trace.json", trace)
        save(folder / "calls.json", lab.calls)
        if provider.failure or status == "interrupted":
            raise RuntimeError(f"{label} interrupted: {provider.failure}")
    data = archive(tree)
    (folder / "tree.tar").write_bytes(data)
    result = {
        "status": status,
        "parents": parents,
        "tree": digest(data),
        "requests": len(meter.calls),
        "usd": sum(r["usd"] for r in meter.calls),
        "page": bool(tree.get("app/index.html")),
        "offers": list(offered(tree)),
        "calls": len(lab.calls),
    }
    if role in OWNERS:
        with Lab() as check:
            try:
                check.add(role, tree)
                check.populate(role, True)
                result["imports"] = True
            except (ValueError, KeyError, TypeError) as exc:
                result.update(imports=False, reason=str(exc)[:200])
    save(folder / "result.json", result)
    print(label, result, flush=True)


def run(base, live, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "study": "workplace",
                "models": {m: SPECS[m] for m in PILOT},
                "jobs": list(jobs()),
                "limits": LIMITS,
                "target": TARGET,
                "sdk": sdk(),
                "code": protocol(
                    [
                        "workplace",
                        "workplace_services",
                        "workplace_trial",
                        "ergonomics",
                        "runner",
                    ]
                ),
            },
        )
        with Lab() as lab:
            for role in ROLES:
                trace, _, _ = conduct(lab, role, ScriptedProvider([says("ok")]))
                assert trace["messages"][0]["parts"][0]["text"] == prompt(role)
        print("Offline prompts passed", flush=True)
        if not live:
            return
        if (base / "ledger.json").exists():
            for row in load(base / "ledger.json"):
                if (
                    row["reserved"]
                    or not (base / row["label"] / "result.json").exists()
                ):
                    raise ValueError("Inspect interrupted run before resuming")
        with ProcessPoolExecutor(
            max_workers=workers, mp_context=get_context("spawn")
        ) as pool:
            for batch in jobs():
                todo = [
                    j for j in batch if not base.joinpath(*j, "result.json").exists()
                ]
                list(pool.map(partial(execute, base=base), todo))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    run(args.base, args.live, args.workers)
