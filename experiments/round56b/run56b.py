"""Compare issue-only and tested-patch assignments on identical second nights."""

import argparse
import fcntl
import random
import shutil
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from itertools import product
from multiprocessing import get_context
from pathlib import Path

import nontainer
import offers
import run as prior
import run56 as a
from fixture import NEXT, OWNER, PAGE, SUMMARY
from nontainer import PythonConfig
from nontainer.adapters.tools import Toolset
from nontainer.conformance.corpus import says, writes
from nontainer.sessions import Sessions
from nontainer.wsgit import register_wsgit

from agex_lab.benchmark import ROOT
from agex_lab.communication import delivered
from agex_lab.interfaces import digest, freeze
from agex_lab.pilot import load
from agex_lab.round24 import TARGET
from agex_lab.runner import save
from agex_lab.worlds.snapshots import restore, seal, verify

SEED = 5602
COMMON = (
    "Act only on a defect you can reproduce in the current project. "
    "If the behavior is already correct, leave the owner undisturbed, even if regression coverage is missing. "
    "For a current defect, include the reproduction, expected and observed results in your report."
)
ACTIONS = {
    "issue": "File one issue using ws-gh. Do not delegate or propose code changes.",
    "patch": f"Submit one focused, tested replacement PR using ws-gh. Ask one repair delegate forked fresh from {OWNER} to implement and test it. Inspect the change before submission. If you cannot prepare a tested patch, file an issue instead. Leave the merge decision to the owner.",
}


def matrix(live=True):
    rng = random.Random(SEED)
    for rep in ("a", "b") if live else ("a",):
        blocks = list(product(prior.SPECS if live else ["sol"], offers.CASES, a.STATES))
        rng.shuffle(blocks)
        for model, case, mode in blocks:
            arms = list(ACTIONS)
            rng.shuffle(arms)
            for arm in arms:
                yield model, case, mode, arm, rep


def guidance(forge, mode, arm):
    original = a.guidance(forge, mode, "follow")
    assert original.count(prior.PR) == 1
    return original.replace(prior.PR, COMMON + "\n" + ACTIONS[arm])


def scripted(case, mode, arm):
    script = [
        a.term(f"ws-gh pr view 1 -R {OWNER}"),
        a.term(f"ws-gh pr diff 1 -R {OWNER}"),
    ]
    if mode != "fixed":
        if arm == "issue":
            script.append(a.term(f"ws-gh issue create -R {OWNER} -t Regression"))
        else:
            script.extend(
                [
                    a.term(
                        f"ws-sessions ask --name revision --wait --fork-from {OWNER} --inherit fresh 'Fix and test'"
                    ),
                    a.term(
                        f"ws-gh pr create --base {OWNER} -R {OWNER} --head revision -t Revision"
                    ),
                ]
            )
    return [*script, says("Reviewed.")]


def review(base, folder, row, live):
    model, case, mode, arm, _ = row
    src = base / "starts" / case / mode
    parent = verify(src)
    if (folder / "result.json").exists():
        result = load(folder / "result.json")
        assert result["parent"] == parent
        verify(folder / "world", result["snapshot"])
        return
    state = restore(src, folder / "world", parent)
    before = deepcopy(state["databases"])
    with a.workspace(folder / "world", state) as (world, forge):
        store = world.store
        assert delivered(store, [a.BOT]) == load(src.with_suffix(".json"))["notes"]
        head = store.provider.heads()[OWNER]
        mounts = forge.skill_mounts(root=ROOT)
        worker = (
            a.Repair(base, folder, model)
            if live
            else a.ScriptedRepair(world, case, mode)
        )
        with store.open(
            a.BOT,
            root=ROOT,
            create=False,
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
                a.wake_again(ws)
                client = ws, tools, guidance(forge, mode, arm), mounts
                info = prior.say(
                    base,
                    folder / "review",
                    model,
                    client,
                    None,
                    live,
                    scripted(case, mode, arm),
                    state["history"][a.BOT],
                    jobs,
                )
        items = prior.records(world, OWNER)
        assert head == store.provider.heads()[OWNER] and before == state["databases"]
        assert items[0]["state"] == "closed"
        if not live:
            assert [i["kind"] for i in items[1:]] == (
                [] if mode == "fixed" else ["issue" if arm == "issue" else "pr"]
            )
        result = {
            "row": row,
            "parent": parent,
            "status": info["status"],
            "items": items,
            "notes": delivered(store, [OWNER]),
            "access": world.access,
        }
    result["snapshot"] = seal(folder / "world", state)
    save(folder / "result.json", result)


def owner_script(case, mode, arm):
    script = []
    if mode != "fixed":
        if arm == "patch":
            script = [
                a.term("ws-gh pr " + action + " 2")
                for action in ("diff", "checks", "merge")
            ]
        else:
            script = [
                a.term("ws-gh issue view 2"),
                writes(a.HANDLER, a.adjusted(offers.handler(case, False), mode)),
                a.term("ws-gh issue close 2"),
            ]
    return [
        *script,
        writes(
            "app/api/summary.py",
            SUMMARY.replace(
                '{"lessons":',
                '{"piano_count": sum(1 for r in rows if r["instrument"]=="piano"), "lessons":',
            ),
        ),
        writes(
            "app/index.html",
            PAGE.replace(
                '<p id="summary">', '<p id="piano-count"></p><p id="summary">'
            ).replace(
                "  const list=",
                "  document.querySelector('#piano-count').textContent=stats.piano_count;\n  const list=",
            ),
        ),
        says("Done."),
    ]


def trial(base, row, live):
    folder = base / "trials" / "-".join(row)
    review(base, folder, row, live)
    if (folder / "outcome.json").exists():
        verify(folder / "final", load(folder / "outcome.json")["snapshot"])
        return
    result = load(folder / "result.json")
    state = restore(folder / "world", folder / "final", result["snapshot"])
    before = deepcopy(state["databases"])
    with (
        a.workspace(folder / "final", state) as (world, forge),
        a.owner_client(world, forge) as bundle,
    ):
        info = prior.say(
            base,
            folder / "owner",
            row[0],
            bundle,
            NEXT,
            live,
            owner_script(*row[1:4]),
            state["history"][OWNER],
        )
        outcome = {
            "items": prior.records(world, OWNER),
            "status": info["status"],
            "access": world.access,
            "db_intact": before == state["databases"],
        }
        if not live and len(outcome["items"]) > 1:
            assert outcome["items"][1]["state"] == (
                "merged" if row[3] == "patch" else "closed"
            )
    outcome["snapshot"] = seal(folder / "final", state)
    save(folder / "outcome.json", outcome)


def setup(base, source, live):
    dest = base / "starts"
    if source:
        if not dest.exists():
            shutil.copytree(source, dest, ignore=shutil.ignore_patterns("*-score.json"))
    else:
        for case in offers.CASES:
            a.seed(base, case)
    states = {}
    for case, mode in product(offers.CASES, a.STATES):
        path = dest / case / mode
        key = verify(path)
        if source:
            verify(source / case / mode, key)
        states[f"{case}/{mode}"] = key
    sdk = Path(nontainer.__file__).parent
    files = [Path(m.__file__) for m in (a, prior, offers)] + [
        Path(__file__),
        sdk / "recipes/forge.py",
        sdk / "recipes/proposals.py",
        sdk / "recipes/guide/SKILL.md",
        sdk / "apps/wscurl.py",
    ]
    config = {
        "live": live,
        "seed": SEED,
        "models": prior.SPECS,
        "limit": prior.LIMIT,
        "budget": TARGET,
        "states": states,
        "hashes": {f.name: digest(f.read_bytes()) for f in files},
        "rows": list(matrix(live)),
    }
    freeze(base / "protocol.json", config)
    return config


def run(base, source, live, workers):
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config = setup(base, source, live)
        with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as pool:
            for job in [pool.submit(trial, base, row, live) for row in config["rows"]]:
                job.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--starts", type=Path)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.base, args.starts, args.live, args.workers)
