"""Round 19B diagnostic. Replay each extension with an explicit maintenance request."""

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
from .benchmark import ROOT, archive, unpack
from .communication import OWNER, PRIMER, delivered
from .communication_report import verify
from .ergonomics import EXTRA, Meter
from .extension import (
    AUTHORS,
    LIMITS,
    RULE,
    SID,
    fixture,
    jobs,
    opening,
    project,
    snapshot,
)
from .extension_grade import grade
from .extension_report import audit, read_turn
from .interfaces import digest, freeze
from .pilot import load
from .runner import (
    MODELS,
    Agent,
    AgexTraces,
    Live,
    Settings,
    Store,
    dump_run,
    populate,
    restore,
    save,
)
from .standing import sources

EXTRA_REQUEST = " Please also verify and adopt the upstream fix for {problem}. Use the updated package for the calculation, keep our {feature} support and test both behaviors."
TARGET = 2.0


def prompt(job):
    kind = job[2]
    problem, feature = (
        ("openings inside fixed busy time", "closed times")
        if kind == "calendar"
        else ("spare-cent ties", "tip")
    )
    return fixture(job)[2][1] + EXTRA_REQUEST.format(problem=problem, feature=feature)


def replay(job, folder, release, provider):
    first = read_turn(folder, 0, {})
    old = read_turn(folder, 1, {})
    request = prompt(job)
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        with store.open(OWNER, root=ROOT) as owner:
            populate(owner, fixture(job)[0])
            owner.commit()
        restore(store, {SID: (first["tree"], first["trace"])})
        with store.open(OWNER, root=ROOT) as owner:
            populate(owner, release)
            head = owner.commit()
        with project(store, job, [OWNER]) as (ws, view):
            agent = Agent(
                provider,
                primer=PRIMER + "\n" + view.primer + "\n" + RULE,
                max_steps=LIMITS["max_steps"],
                settings=Settings(
                    max_tokens=LIMITS["max_tokens"], extra={"timeout": 90}
                ),
            )
            tools = Toolset(ws, send_to=[OWNER])
            with closing(agent.session(ws, toolset=tools)) as s:
                if (
                    len(s.runs) != 1
                    or dump_run(s.runs[0])["messages"] != first["trace"]["messages"]
                    or snapshot(ws, view) != first["tree"]
                    or s._system().text != old["request"]["system"]
                    or {t.name: t.description for t in tools.tools()}
                    != old["request"]["tools"]
                ):
                    raise ValueError(f"Different restoration {job}")
                out = s.say(request)
                if getattr(provider, "failure", None) or out.status == "interrupted":
                    raise RuntimeError(f"Interrupted {job}")
                trace = dump_run(s.runs[-1])
                note = old["trace"]["messages"][0]["parts"][0]["text"]
                opening(trace, request, note)
                return {
                    "request": {"head": head, "prompt": request},
                    "tree": snapshot(ws, view),
                    "before": first["tree"],
                    "initial": first["before"],
                    "trace": trace,
                    "status": out.status,
                    "notes": delivered(store, [OWNER]),
                }


def execute(job, *, base, prior, trees):
    label = "/".join(job)
    folder = base / label
    if (folder / "result.json").exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    meter = Meter(base, job[1], label)
    with patch.dict(MODELS, EXTRA):
        provider = Live(meter)
    with patch.object(ergonomics, "TARGET", TARGET):
        rec = replay(job, prior / label, trees[job[2]], provider)
    (folder / "tree.tar").write_bytes(archive(rec.pop("tree")))
    (folder / "before.tar").write_bytes(archive(rec.pop("before")))
    rec.pop("initial")
    for key in ("request", "trace"):
        save(folder / (key + ".json"), rec.pop(key))
    rec.update(
        requests=len(meter.calls),
        usd=sum(r["usd"] for r in meter.calls),
        hashes={p.name: digest(p.read_bytes()) for p in folder.iterdir()},
    )
    save(folder / "result.json", rec)
    print(label, rec["status"], rec["requests"], flush=True)


def run(parent, prior, base, live):
    audit(parent, prior)
    saved = sources(parent)
    trees = {k: saved[k, a] for k, a in AUTHORS.items()}
    todo = [job for job in jobs() if job[0] == "B"]
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "parents": digest((prior / "grades.json").read_bytes()),
                "code": digest(Path(__file__).read_bytes()),
                "jobs": todo,
                "target": TARGET,
                "extra": EXTRA_REQUEST,
            },
        )
        for job in todo:
            replay(
                job, prior.joinpath(*job), trees[job[2]], ScriptedProvider([says("ok")])
            )
        print("All returning histories match", flush=True)

        def ledger():
            return load(base / "ledger.json") if (base / "ledger.json").exists() else []

        if live:
            if any(
                r["reserved"] or not (base / r["label"] / "result.json").exists()
                for r in ledger()
            ):
                raise ValueError("Inspect interruption")
            with ProcessPoolExecutor(
                max_workers=4, mp_context=get_context("spawn")
            ) as pool:
                list(
                    pool.map(
                        partial(execute, base=base, prior=prior, trees=trees), todo
                    )
                )
        if ledger():
            rows = []
            for job in todo:
                folder = base.joinpath(*job)
                result = load(folder / "result.json")
                verify(
                    folder, result, [c for c in ledger() if c["label"] == "/".join(job)]
                )
                old = read_turn(prior.joinpath(*job), 0, {})
                rec = result | {
                    "request": load(folder / "request.json"),
                    "tree": unpack((folder / "tree.tar").read_bytes()),
                    "before": unpack((folder / "before.tar").read_bytes()),
                    "initial": old["before"],
                }
                if rec["before"] != old["tree"] or rec["request"]["prompt"] != prompt(
                    job
                ):
                    raise ValueError("Different start")
                rows.append({"job": job, **result, **grade(job, 1, rec, trees[job[2]])})
            freeze(base / "grades.json", rows)
            for arm in ("managed", "writable"):
                rs = [r for r in rows if r["job"][-1] == arm]
                print(
                    arm,
                    {
                        k: sum(r[k] for r in rs)
                        for k in ("passed", "adopted", "policy", "requests", "usd")
                    },
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("parent", "prior", "base"):
        p.add_argument(arg, type=Path)
    p.add_argument("--live", action="store_true")
    a = p.parse_args()
    run(a.parent, a.prior, a.base, a.live)
