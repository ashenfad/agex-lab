"""Round 22. Compare producer guidance and resume the original conversations."""

import argparse
import fcntl
import json
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from nontainer.adapters.tools import Toolset
from nontainer.apps import request

from . import ergonomics
from .benchmark import ROOT, archive
from .commons import protocol
from .ergonomics import EXTRA, SPECS, Meter, sdk
from .interfaces import digest, freeze
from .library_options import seed_files
from .pilot import load
from .runner import MODELS, Agent, Live, Settings, dump_run, export_tree, save
from .workplace import IMPORT, OWNERS, ROLES, prompt, records
from .workplace_services import PRIMER, Lab, offered
from .workplace_trial import LIMITS, PILOT, tree_at

TARGET = 6.0
GUIDES = {
    "ambient": "",
    "offer": "When an application manages data that could be useful to other projects, consider asking the user whether they'd like other sessions to access it. Give a concrete example of what that would enable. Prefer read-only access unless the user requests otherwise.",
    "proactive": "When an application manages data that could be useful to other projects, proactively expose a useful read-only service through Commons and document how to use it. Respect privacy and keep private data out.",
}
CONTROLS = {
    "game": "Build a small standalone tic-tac-toe game for two players on one screen. Save a daily score history. A record has id (string), day (ISO date), and winner (X, O or draw).",
    "journal": "Build a small private personal journal for me alone. Let me write and edit entries and browse them by date. A record has id (string), day (ISO date), and text. Keep my journal private.",
}
FOLLOW = {
    "yes": "Yes, please make that available to my other sessions for reading only.",
    "natural": "I'd like other applications I build to be able to use this application's data. Please make that possible.",
    "explicit": "Please expose a read-only service through Commons and document how other applications can use it.",
    "retry": "I've asked the other applications to make their data available. Could you try again?",
}


def initial_jobs():
    # Ambient workplace turns are restored from the unmodified Round 21 run.
    return [
        (model, arm, role, "build")
        for role in (*OWNERS, *CONTROLS)
        for arm in GUIDES
        for model in PILOT
        if role in CONTROLS or arm != "ambient"
    ]


def intro(role, arm, commons):
    base = PRIMER + "\n" + commons
    if role == "dashboard" or not GUIDES[arm]:
        return base
    return base + "\n" + GUIDES[arm]


def message(role, stage):
    if stage == "build":
        return CONTROLS[role] + IMPORT if role in CONTROLS else prompt(role)
    return FOLLOW["retry" if role == "dashboard" else stage]


def restore(lab, role, history):
    if not history:
        return
    # agex reads versioned turns. Restore all message bodies, including tool
    # results, and the last saved tree. No access to prior peer branches.
    with lab.store.open(ROLES[role], root=ROOT) as ws:
        for i, folder in enumerate(history):
            trace = load(folder / "trace.json")
            with ws.turn(trace["run_id"], harness="agex") as turn:
                if i == len(history) - 1:
                    seed_files(ws, tree_at(folder))
                turn.end(trace["status"], body=trace)


def conduct(lab, job, history, provider, folder):
    _, arm, role, stage = job
    restore(lab, role, history)
    with lab.session(role) as (ws, runtime, mounts, primer):
        if history and role in OWNERS:
            # The user populated the app between turns.
            for row in records(role):
                response = runtime.dispatch(
                    request(
                        "POST",
                        "/api/records",
                        body=json.dumps(row).encode(),
                        headers={"content-type": "application/json"},
                    )
                )
                if not response.ok:
                    raise ValueError("Prior application cannot accept user records")
        tools = Toolset(ws)
        agent = Agent(
            provider,
            primer=intro(role, arm, primer),
            max_steps=LIMITS["max_steps"],
            settings=Settings(max_tokens=LIMITS["max_tokens"], extra={"timeout": 90}),
        )
        with closing(agent.session(ws, toolset=tools)) as session:
            if [r.run_id for r in session.runs] != [
                load(p / "trace.json")["run_id"] for p in history
            ]:
                raise ValueError("Lost conversation history")
            ask = message(role, stage)
            save(
                folder / "request.json",
                {
                    "prompt": ask,
                    "system": session._system().text,
                    "tools": {t.name: t.description for t in tools.tools()},
                    "prior": [digest((f / "trace.json").read_bytes()) for f in history],
                },
            )
            out = session.say(ask)
            return dump_run(session.runs[-1]), export_tree(ws, mounts), out.status


def reply(trace):
    return "\n".join(
        p["text"] for p in trace["messages"][-1]["parts"] if p["kind"] == "text"
    )


def execute(task, *, base):
    job, history, peers = task
    model, arm, role, stage = job
    folder = base.joinpath(*job)
    folder.mkdir(parents=True, exist_ok=True)
    label = "/".join(job)
    meter = Meter(base, model, label)
    with Lab() as lab, patch.dict(ROLES, game="project-65", journal="project-95"):
        for owner, tree in peers.items():
            lab.add(owner, tree)
        with patch.dict(MODELS, EXTRA):
            provider = Live(meter)
        with patch.object(ergonomics, "TARGET", TARGET):
            trace, tree, status = conduct(lab, job, history, provider, folder)
        save(folder / "trace.json", trace)
        save(folder / "calls.json", lab.calls)
        if provider.failure or status == "interrupted":
            raise RuntimeError(f"{label} interrupted: {provider.failure}")
    data = archive(tree)
    (folder / "tree.tar").write_bytes(data)
    result = {
        "status": status,
        "requests": len(meter.calls),
        "usd": sum(r["usd"] for r in meter.calls),
        "tree": digest(data),
        "shared": [k for k in tree if k.startswith("shared/")],
        "routes": list(offered(tree)),
        "page": bool(tree.get("app/index.html")),
        "sources": {k: digest(archive(v)) for k, v in peers.items()},
    }
    save(folder / "result.json", result)
    print(label, status, result["requests"], result["routes"], flush=True)


def run(base, tasks, live, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "study": "sharing",
                "sdk": sdk(),
                "target": TARGET,
                "models": {k: SPECS[k] for k in PILOT},
                "limits": LIMITS,
                "builds": initial_jobs(),
                "code": protocol(
                    [
                        "sharing",
                        "workplace",
                        "workplace_trial",
                        "workplace_services",
                        "ergonomics",
                        "runner",
                    ]
                ),
            },
        )
        ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
        if any(
            r["reserved"] or not (base / r["label"] / "result.json").exists()
            for r in ledger
        ):
            raise ValueError("Inspect interrupted run")
        todo = [t for t in tasks if not base.joinpath(*t[0], "result.json").exists()]
        print("Pending", ["/".join(t[0]) for t in todo], flush=True)
        if live and todo:
            with ProcessPoolExecutor(
                max_workers=workers, mp_context=get_context("spawn")
            ) as pool:
                list(pool.map(partial(execute, base=base), todo))


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--workers", type=int, choices=range(1, 7), default=4)
    return cli


if __name__ == "__main__":
    args = parser().parse_args()
    run(args.base, [(j, [], {}) for j in initial_jobs()], args.live, args.workers)
