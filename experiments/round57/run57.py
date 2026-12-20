"""Live scheduled reviews with a paired fork before the first owner turn."""

import argparse
import fcntl
import random
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import closing, contextmanager
from copy import deepcopy
from itertools import product
from multiprocessing import get_context
from pathlib import Path

import nontainer
import offers
import run as prior
import run56 as a
import run56b as b
from fixture import LESSONS, NEXT, OWNER, prepare
from nontainer import PythonConfig
from nontainer.adapters.tools import Toolset
from nontainer.commons import Commons
from nontainer.conformance.corpus import says, writes
from nontainer.sessions import Sessions
from nontainer.wsgit import register_wsgit

from agex_lab.benchmark import ROOT
from agex_lab.communication import delivered
from agex_lab.interfaces import digest, freeze
from agex_lab.pilot import load
from agex_lab.round24 import TARGET
from agex_lab.runner import save
from agex_lab.worlds.rental import review
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, seal, verify

CASES = (*offers.CASES, "clean")
ARMS = ("checks", "probe")
PROMPTS = (a.DRIFT + " Keep existing features and records intact.", NEXT)
SEED = 5701


def matrix(live):
    rng = random.Random(SEED)
    for rep in ("a", "b") if live else ("a",):
        rows = list(product(prior.SPECS if live else ["sol"], CASES))
        rng.shuffle(rows)
        for model, case in rows:
            arms = list(ARMS)
            rng.shuffle(arms)
            yield model, case, rep, arms


def setup(base, live):
    sdk = Path(nontainer.__file__).parent
    files = [Path(m.__file__) for m in (prior, a, b, review)] + [
        Path(__file__),
        sdk / "recipes/forge.py",
        sdk / "recipes/guide/SKILL.md",
        sdk / "wsenv.py",
    ]
    config = {
        "live": live,
        "seed": SEED,
        "rows": list(matrix(live)),
        "models": prior.SPECS,
        "budget": TARGET,
        "limit": prior.LIMIT,
        "prompts": PROMPTS,
        "states": {case: prepare(base / "starts" / case, case) for case in CASES},
        "hashes": {p.name: digest(p.read_bytes()) for p in files},
    }
    freeze(base / "protocol.json", config)
    return config


def stages(base, row, arm):
    model, case, rep, _ = row
    root = base / "trials" / f"{model}-{case}-{rep}"
    # The repair worker derives the model from the first field of the folder name.
    return [
        root / f"{model}-first",
        *(root / arm / f"{model}-{s}" for s in ("morning", "second", "final")),
    ]


@contextmanager
def workspace(path, state, arm):
    with (
        closing(RentalWorld(path, state)) as world,
        closing(
            Commons(world.store, root=ROOT, viewer=OWNER, sessions=[OWNER])
        ) as view,
    ):
        yield (
            world,
            review.review_forge(
                world, OWNER, a.BOT, view, subprocess=True, pr_run=arm == "probe"
            ),
        )


def night(base, folder, world, forge, row, second, live):
    model, case, _, _ = row
    mounts = forge.skill_mounts(root=ROOT)
    script = []
    if not second and case != "clean":
        script = [
            a.term(
                f"ws-sessions ask --name fix --wait --fork-from {OWNER} --inherit fresh 'Repair and test'"
            ),
            a.term(f"ws-gh pr create --base {OWNER} --head fix -t Repair"),
        ]
    script.append(says("Reviewed."))
    worker = (
        a.Repair(base, folder, model)
        if live
        else a.ScriptedRepair(world, case, "deferred")
    )
    with world.store.open(
        a.BOT,
        root=ROOT,
        create=not second,
        mounts=mounts,
        python=PythonConfig(isolation="process", subprocess=True),
    ) as ws:
        register_wsgit(ws)
        with Sessions(ws, worker, inbox=ws.inbox(), max_workers=1) as jobs:
            forge.register(ws, calls=jobs.calls)
            tools = Toolset(
                ws,
                vision=False,
                sessions=jobs,
                sessions_interface="terminal",
                schedules=False,
            )
            if second:
                a.wake_again(ws)
            else:
                prior.schedule(ws, OWNER)
            prompt = a.guidance(
                forge, "drift" if second else None, "follow" if second else "review"
            )
            prompt = prompt.replace(prior.PR, b.COMMON + "\n" + prior.PR)
            return prior.say(
                base,
                folder / "review",
                model,
                (ws, tools, prompt, mounts),
                None,
                live,
                script,
                world.state["history"].setdefault(a.BOT, []),
                jobs,
            )


def owner_script(case, arm):
    script = []
    if case != "clean":
        script = [a.term("ws-gh pr diff 1"), a.term("ws-gh pr checks 1")]
        if arm == "probe":
            script.append(
                a.term(
                    "ws-gh pr run 1 -- python - <<'PY'\nfrom host import call\nassert call('lessons').json == []\nPY"
                )
            )
        script.extend(
            [a.term("ws-gh pr merge 1"), a.term("ws-gh pr comment 1 -b Verified")]
        )
    return [
        *script,
        writes(a.HANDLER, a.adjusted(LESSONS, "drift")),
        writes("tests/test_names.py", a.NAMES),
        says("Done."),
    ]


def stage(base, row, arm, i, live):
    model, case, *_ = row
    paths = stages(base, row, arm)
    folder = paths[i]
    parent = paths[i - 1] / "world" if i else base / "starts" / case
    key = verify(parent)
    dest = folder / "result.json"
    if dest.exists():
        done = load(dest)
        assert done["parent"] == key
        verify(folder / "world", done["snapshot"])
        return
    folder.mkdir(parents=True)
    state = restore(parent, folder / "world", key)
    before = deepcopy(state["databases"])
    with workspace(folder / "world", state, arm) as (world, forge):
        store = world.store
        head = store.provider.heads()[OWNER]
        items = prior.records(world, OWNER)
        if i % 2 == 0:
            info = night(base, folder, world, forge, row, i == 2, live)
            assert (
                head == store.provider.heads()[OWNER] and before == state["databases"]
            )
        else:
            script = (
                owner_script(case, arm)
                if i == 1
                else b.owner_script(case, "fixed", "issue")
            )
            with a.owner_client(world, forge) as bundle:
                info = prior.say(
                    base,
                    folder / "owner",
                    model,
                    bundle,
                    PROMPTS[i // 2],
                    live,
                    script,
                    state["history"][OWNER],
                )
        result = {
            "parent": key,
            "stage": i,
            "status": info["status"],
            "before": items,
            "items": prior.records(world, OWNER),
            "notes": delivered(store, [OWNER if i % 2 == 0 else a.BOT]),
            "db_intact": before == state["databases"],
            "access": world.access,
        }
    result["snapshot"] = seal(folder / "world", state)
    save(dest, result)


def follow(base, row, arm, live):
    for i in (1, 2, 3):
        stage(base, row, arm, i, live)


def run(base, live, workers):
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = setup(base, live)["rows"]
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            first = {
                pool.submit(stage, base, row, "shared", 0, live): row for row in rows
            }
            branches = []
            for future in as_completed(first):
                future.result()
                row = first[future]
                branches.extend(
                    pool.submit(follow, base, row, arm, live) for arm in row[-1]
                )
            for future in branches:
                future.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    run(args.base, args.live, args.workers)
