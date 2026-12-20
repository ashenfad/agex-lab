"""Matched maintenance tasks with a runnable issue or the same report plus a PR."""

import argparse
import fcntl
import shlex
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path

import desk59 as d
import findings as f
import run59 as r
import score59

from agex_lab.interfaces import digest, freeze

ARMS = ("issue", "patch")
DAYS = {"staffing": 1, "inventory": 1, "reservations": 4}


def matrix(live):
    for i, role in enumerate(d.LEGACY):
        for rep in range(2 if live else 1):
            for j, model in enumerate(r.prior.SPECS if live else ["sol"]):
                arms = ARMS if (i + j + rep) % 2 == 0 else ARMS[::-1]
                for arm in arms:
                    yield model, role, rep, arm


def folder(base, row):
    m, role, rep, arm = row
    return base / "trials" / m / role / str(rep) / arm


def setup(base, live):
    base.mkdir(parents=True, exist_ok=True)
    sources = [
        Path(m.__file__) for m in (d, d.old, r, r.previous, r.prior, f, score59)
    ] + [Path(__file__)]
    sdk = Path(r.nontainer.__file__).parent
    sources.extend([sdk / "recipes/forge.py", sdk / "recipes/guide/SKILL.md"])
    config = {
        "live": live,
        "start": d.seed(base / "start"),
        "models": r.prior.SPECS,
        "budget": r.TARGET,
        "limit": r.prior.LIMIT,
        "rows": list(matrix(live)),
        "reports": {role: f.body(role) for role in d.LEGACY},
        "hashes": {p.name: digest(p.read_bytes()) for p in sources},
    }
    freeze(base / "protocol.json", config)
    return config


class Worker(r.Worker):
    def run(self, session, task, *, budget=None):
        if self.live:
            return super().run(session, task, budget=budget)
        with self.world.store.open(session, root=r.ROOT, create=False) as ws:
            ws.files.write(d.target(self.role), d.GOOD[self.role])
            ws.files.write("tests/test_edge.py", f.source(self.role))
            ws.index.commit("Repair and cover edge case")
        return "Repaired."


def file_report(base, dest, row, world, forge, live):
    model, role, _, arm = row
    sid = d.SIDS[role]
    mounts = forge.skill_mounts(root=r.ROOT)
    worker = Worker(base, dest, model, world, live)
    worker.role = role
    with world.store.open(
        r.BOT,
        root=r.ROOT,
        mounts=mounts,
        python=r.PythonConfig(isolation="process", subprocess=True),
    ) as ws:
        r.register_wsgit(ws)
        with r.Sessions(
            ws,
            worker,
            inbox=ws.inbox(),
            calls=world.store.calls(ws.session),
            max_workers=1,
        ) as jobs:
            worker.calls = jobs.calls
            forge.register(ws, calls=jobs.calls)
            tools = r.Toolset(
                ws,
                vision=False,
                sessions=jobs,
                sessions_interface="terminal",
                schedules=False,
            )
            r.wake(ws, 1)
            steps = []
            create = f"issue create -R {sid}"
            if arm == "patch":
                task = (
                    "Make a focused repair to this report. Include the supplied test unchanged in tests/test_edge.py, verify it and commit the work.\n"
                    + f.body(role)
                )
                steps.append(
                    r.prior.terminal(
                        f"ws-sessions ask --name repair --wait --fork-from {sid} --inherit fresh "
                        + shlex.quote(task)
                    )
                )
                create = f"pr create --base {sid} --head repair"
            steps.append(
                r.prior.terminal(
                    f"ws-gh {create} -t {shlex.quote(f.TITLES[role])} --body - <<'FINDING'\n{f.body(role)}\nFINDING"
                )
            )
            r.prior.say(
                base,
                dest / "review",
                model,
                (ws, tools, r.agenda(1), mounts),
                None,
                False,
                [*steps, r.says("Filed.")],
                world.state["history"].setdefault(r.BOT, []),
                jobs,
            )


def trial(base, row, live):
    model, role, _, arm = row
    dest = folder(base, row)
    sid = d.SIDS[role]
    parent = r.verify(base / "start")
    if (dest / "result.json").exists():
        r.verify(dest / "world", r.load(dest / "result.json")["snapshot"])
        return
    dest.mkdir(parents=True)
    src = dest / "world"
    state = r.restore(base / "start", src, parent)
    with closing(r.RentalWorld(src, state)) as world:
        forge = r.forge_for(world)
        heads = {s: world.store.provider.heads()[s] for s in d.SIDS.values()}
        file_report(base, dest, row, world, forge, live)
        assert all(world.store.provider.heads()[s] == h for s, h in heads.items())
        before = r.ledger(world)[role]
        assert len(before) == 1 and before[0]["kind"] == (
            "pr" if arm == "patch" else "issue"
        ), dest
        assert before[0]["body"].strip() == f.body(role)
        pending = r.notes(world)
        assert list(pending) == [sid] and len(pending[sid]) == 1
        # No other owner turns in this isolated comparison.
        outcome = r.owner(base, dest, model, world, forge, DAYS[role], role, arm, live)
        assert all(
            world.store.provider.heads()[s] == h for s, h in heads.items() if s != sid
        )
        rec = {
            "parent": parent,
            "status": outcome["status"],
            "before": before,
            "incoming": pending[sid][0],
            "after": r.ledger(world)[role],
            "notes": r.notes(world),
            "access": world.access,
            "intact": all(
                state["databases"][s] == d.DATA[k] for k, s in d.SIDS.items()
            ),
        }
    rec["snapshot"] = r.seal(src, state)
    r.save(dest / "result.json", rec)


def run(base, live, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        setup(base, live)
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            proofs = [pool.submit(f.verify_test, base, role) for role in d.LEGACY]
            for proof in proofs:
                proof.result()
            jobs = [pool.submit(trial, base, row, live) for row in matrix(live)]
            for job in jobs:
                job.result()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--workers", type=int, default=3)
    args = cli.parse_args()
    run(args.base, args.live, args.workers)
