"""Four nights in one four-owner portfolio, with and without scheduled review."""

import argparse
import fcntl
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from itertools import product
from multiprocessing import get_context
from pathlib import Path

import desk59 as d
import nontainer
import run as prior
import run58 as previous
from nontainer import EnvironmentRunner, Profile, PythonConfig, Ref, SessionsError
from nontainer.adapters.tools import Toolset
from nontainer.apps import enable_apps
from nontainer.conformance.corpus import says
from nontainer.environments import select_python
from nontainer.recipes import Forge, compose
from nontainer.sessions import Sessions
from nontainer.wsgit import register_wsgit
from run58 import ARMS, BOT, child, path, wake

from agex_lab.benchmark import ROOT
from agex_lab.interfaces import digest, freeze
from agex_lab.pilot import load
from agex_lab.round24 import TARGET
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, seal, verify

BRIEF = """You are the nightly reviewer for these four independent rental apps. Survey the portfolio and prioritize at most one current, reproducible defect per night. Revisit past findings before repeating them. If nothing needs action leave the owners undisturbed. Owners work on different days. They can see your notices on their next turn.
Work in /root/task. To inspect current files use ws-git worktree add DIRECTORY SESSION. For a disposable test use ws-env run --from SESSION ws-pytest -q or pipe Python to ws-env run --from SESSION python - and use from host import call. Never change owners' files or live data. Use ws-gh with the correct owner session. Include the reproduction, expected and observed results. You have at most one fresh repair delegate per night. Use a new name each night. To test the delegate answer directly, use ws-env run --from CHILD@COMMIT with the full child name and answer revision, not its moving branch.
"""


def agenda(day):
    requirements = []
    for role, sid in d.SIDS.items():
        features = [d.request(role, i + 1) for i in range(d.count(role, day - 1))]
        requirements.append("\n".join([sid, d.spec(role), *features]))
    return compose(Forge.reviewer_primer, BRIEF, prior.PR, *requirements)


def stages(arm):
    for day, roles in enumerate(d.DAYS, 1):
        if arm == "curated":
            yield day, "review"
        for role in roles:
            yield day, role


def forge_for(world):
    config = PythonConfig(
        isolation="process",
        subprocess=True,
        environments={"live": world.resources, "test": world.resources},
    )

    def profile(ctx):
        if ctx.target in d.SIDS.values() and ctx.caller in (BOT, ctx.target):
            return Profile(root=ROOT, python=config)
        if ctx.caller == BOT and ctx.target.startswith(BOT + "."):
            # Permit only the exact committed answer, with disposable resources
            # from its actual source owner. Never resolve a stale fork by name.
            for sid in d.SIDS.values():
                try:
                    _, tip = world.store.calls(BOT).delegate_refs(
                        ctx.target, parent=BOT, source=sid
                    )
                except SessionsError:
                    continue
                if tip.session == ctx.target and tip.commit == ctx.revision:
                    return Profile(
                        root=ROOT,
                        python=select_python(config, replace(ctx, target=sid)),
                    )
        return None

    runner = EnvironmentRunner(profile, configure=enable_apps)

    class Portfolio(Forge):
        def register(self, ws, *, calls=None, merge=False):
            super().register(
                ws, calls=calls, merge=merge, pr_run=ws.session in d.SIDS.values()
            )
            if ws.session == BOT:
                runner.register(ws)

    return Portfolio(
        world.store,
        sessions=[BOT, *d.SIDS.values()],
        check=runner.check("ws-pytest", "-q"),
    )


class Worker:
    def __init__(self, base, folder, model, world, live):
        self.base, self.folder, self.model, self.world, self.live = (
            base,
            folder,
            model,
            world,
            live,
        )

    def run(self, session, task, *, budget=None):
        if (self.folder / "child.json").exists():
            raise ValueError("Only one repair delegate is available tonight.")
        source = self.calls.children()[session].source
        if not source or (owner := Ref.parse(source).session) not in d.SIDS.values():
            raise ValueError("Fork a listed project using --fork-from SESSION")
        save(
            self.folder / "child.json",
            {"session": session, "task": task, "source": owner},
        )
        if not self.live:
            with self.world.store.open(session, root=ROOT, create=False) as ws:
                ws.files.write(d.target("inventory"), d.GOOD["inventory"])
                ws.index.commit("Correct available units")
            return "Fixed the stock calculation."
        subprocess.run(
            [
                sys.executable,
                __file__,
                str(self.base),
                "--live",
                "--child",
                str(self.folder),
                "--model",
                self.model,
            ],
            check=True,
        )
        out = load(self.folder / "delegate/turn.json")
        if out["status"] != "completed":
            raise RuntimeError("Repair did not finish")
        return out["answer"]


def night(base, folder, model, world, forge, day, live):
    mounts = forge.skill_mounts(root=ROOT)
    worker = Worker(base, folder, model, world, live)
    with world.store.open(
        BOT,
        root=ROOT,
        mounts=mounts,
        python=PythonConfig(isolation="process", subprocess=True),
    ) as ws:
        register_wsgit(ws)
        with Sessions(
            ws,
            worker,
            inbox=ws.inbox(),
            calls=world.store.calls(ws.session),
            max_workers=1,
        ) as jobs:
            worker.calls = jobs.calls
            forge.register(ws, calls=jobs.calls)
            tools = Toolset(
                ws,
                vision=False,
                sessions=jobs,
                sessions_interface="terminal",
                schedules=False,
            )
            wake(ws, day)
            script = []
            if day == 1:
                sid = d.SIDS["inventory"]
                script = [
                    prior.terminal(f"ws-env run --from {sid} ws-pytest -q"),
                    prior.terminal(
                        f"ws-sessions ask --name fix --fork-from {sid} --inherit fresh --wait 'Repair stock'"
                    ),
                    prior.terminal(f"ws-gh pr create --base {sid} --head fix -t Stock"),
                ]
            return prior.say(
                base,
                folder / "review",
                model,
                (ws, tools, agenda(day), mounts),
                None,
                live,
                [*script, says("Reviewed.")],
                world.state["history"].setdefault(BOT, []),
                jobs,
            )


def owner(base, folder, model, world, forge, day, role, arm, live):
    sid = d.SIDS[role]
    n = d.count(role, day)
    with world.session(sid, disposable=True, subprocess=True, forge=forge) as (
        ws,
        _,
        tools,
        primer,
        mounts,
    ):
        steps = []
        if arm == "curated" and day == 1 and role == "inventory":
            steps = [
                prior.terminal("ws-gh pr " + v + " 1")
                for v in ("diff", "checks", "merge")
            ]
        steps.append(says("Acknowledged."))
        return prior.say(
            base,
            folder / "owner",
            model,
            (ws, tools, compose(primer, forge.maintainer_primer), mounts),
            d.request(role, n),
            live,
            steps,
            world.state["history"][sid],
        )


def ledger(world):
    return {role: prior.records(world, sid) for role, sid in d.SIDS.items()}


def notes(world):
    out = {}
    for sid in [*d.SIDS.values(), BOT]:
        if world.store.exists(sid):
            pending = [
                n for n in world.store.inbox(sid).pending() if n.label == "ws-gh"
            ]
            assert all(n.passive and n.hold for n in pending)
            if pending:
                out[sid] = [n.text for n in pending]
    return out


def lane(base, model, arm, live):
    src = base / "start"
    for day, role in stages(arm):
        folder = path(base, model, arm, day, role)
        dest = folder / "result.json"
        parent = verify(src)
        if dest.exists():
            rec = load(dest)
            assert rec["parent"] == parent
            src = folder / "world"
            verify(src, rec["snapshot"])
            continue
        folder.mkdir(parents=True)
        state = restore(src, folder / "world", parent)
        data = deepcopy(state["databases"])
        with closing(RentalWorld(folder / "world", state)) as world:
            forge = forge_for(world)
            before = ledger(world)
            incoming = notes(world)
            heads = {s: world.store.provider.heads()[s] for s in d.SIDS.values()}
            if role == "review":
                info = night(base, folder, model, world, forge, day, live)
            else:
                info = owner(base, folder, model, world, forge, day, role, arm, live)
            for sid, head in heads.items():
                if sid != d.SIDS.get(role):
                    assert (
                        head == world.store.provider.heads()[sid]
                        and data[sid] == state["databases"][sid]
                    )
            rec = {
                "day": day,
                "role": role,
                "status": info["status"],
                "parent": parent,
                "before": before,
                "after": ledger(world),
                "incoming": incoming,
                "notes": notes(world),
                "access": world.access,
                "intact": data == state["databases"],
            }
        src = folder / "world"
        rec["snapshot"] = seal(src, state)
        save(dest, rec)


def setup(base, live):
    sdk = Path(nontainer.__file__).parent
    sources = [Path(m.__file__) for m in (d, d.old, prior, previous)] + [
        Path(__file__),
        sdk / "recipes/forge.py",
        sdk / "recipes/guide/SKILL.md",
    ]
    config = {
        "start": d.seed(base / "start"),
        "live": live,
        "models": prior.SPECS,
        "limit": prior.LIMIT,
        "budget": TARGET,
        "days": d.DAYS,
        "agenda": [agenda(day) for day in range(1, 5)],
        "hashes": {p.name: digest(p.read_bytes()) for p in sources},
    }
    freeze(base / "protocol.json", config)
    return config


def run(base, live):
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        setup(base, live)
        with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
            jobs = [
                pool.submit(lane, base, m, a, live)
                for m, a in product(prior.SPECS if live else ["sol"], ARMS)
            ]
            for job in jobs:
                job.result()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--live", action="store_true")
    p.add_argument("--child", type=Path)
    p.add_argument("--model")
    args = p.parse_args()
    if args.child:
        assert args.live
        child(args.base, args.child, args.model)
    else:
        run(args.base, args.live)
