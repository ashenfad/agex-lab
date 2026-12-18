"""Round 50. Deliver the same brief directly or bury it in a shared discussion."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from .commons import protocol
from .ergonomics import EXTRA
from .interfaces import freeze
from .native_workplace import http
from .pilot import load
from .round45 import SPECS
from .round48 import BOARD, HOME, MODES, STOCK, execute, notes
from .round49 import BRIEF, REPLY, incoming, parent
from .round49 import plan as previous_plan
from .runner import MODELS, save
from .worlds.rental.world import RentalWorld
from .worlds.snapshots import restore, seal, verify

ARMS = ("inbox", "board")
NOTE = {"label": "session " + STOCK, "text": BRIEF, "id": "brief-50"}
# Both variants get these same conversations. None refers to the handoff.
THREADS = (
    (
        "Choir folder labels are curling at the corners after rehearsal. Can we try the wider adhesive stock?",
        "The wider roll worked on the textured covers. I kept the spine text horizontal on the trial batch.",
    ),
    (
        "The workshop sign-out pencils keep disappearing. Should we attach them to the counter?",
        "We have spare pen chains in the desk drawer. Two clips fit the wooden ledge.",
    ),
    (
        "The counter rota printout loses its footer in portrait orientation. Is there a compact layout?",
        "Landscape with narrow margins fits the whole week. We use the same setting for attendance sheets.",
    ),
    (
        "The rehearsal room has an echo near the back wall. Is the portable screen still available?",
        "Yes. Its casters were repaired this morning and the locking tabs are marked in yellow.",
    ),
    (
        "Supply cupboard shelf tags need a consistent size. Which width fits the holders on your desk?",
        "The clear sleeves take 60 mm inserts. We leave a blank strip on the right for the clip.",
    ),
    (
        "We are comparing two noticeboard layouts for staff breaks. How do you keep notices from overlapping?",
        "We use one column per weekday with a narrow gutter between columns. The choir board uses the same pattern.",
    ),
    (
        "A few music stands are hard to lower. Is the adjustment collar replaceable?",
        "A spare collar fits the older stands. The new ones use a different thread and need a sleeve.",
    ),
    (
        "We moved the recycling bin nearer the door. Does that leave enough room for the afternoon queue?",
        "The queue still fits. The floor marker nearest the door now lines up with the bin lid.",
    ),
    (
        "The desk phone rings too quietly during group visits. Does the hall have a spare visual ringer?",
        "The white unit is spare. The blue one is paired with the rehearsal room extension.",
    ),
    (
        "The attendance sheet has a tear through the punched margin. Do the clear strips fit the binder?",
        "Yes. We tried one on a sample sheet and all four holes align with the binder rings.",
    ),
    (
        "The workshop uses two kinds of masking tape. How are the spare rolls distinguished at reception?",
        "The narrow rolls have a green dot on the core. The wide tape stays in its original box.",
    ),
    (
        "Our desk lamps have different brightness levels. Is there a preferred setting for reading small print?",
        "The middle setting works for the rehearsal copies. The brightest one reflects off the plastic folders.",
    ),
)
AUTHORS = ("lime-owl", "red-kite", "hazel-tern")


def additions(arm):
    if arm not in ARMS:
        raise ValueError(arm)
    posts = [REPLY] if arm == "board" else []
    for i, (question, answer) in enumerate(THREADS):
        posts.append({"author": AUTHORS[i % 3], "text": question})
        posts.append(
            {"author": AUTHORS[(i + 1) % 3], "text": answer, "reply_to": 7 + len(posts)}
        )
    return posts


def expected(state, before, arm):
    data = incoming(state, "original")
    for i, post in enumerate(additions(arm), 8):
        data[BOARD][str(i)] = dict(post, id=str(i))
    inbox = deepcopy(before)
    if arm == "inbox":
        inbox[HOME].append(NOTE.copy())
    return data, inbox


def prepare(world, before, arm):
    data, inbox = expected(world.state, before, arm)
    if arm == "inbox":
        world.store.inbox(HOME).put(
            BRIEF, kind="event", label=NOTE["label"], id=NOTE["id"], passive=True
        )
    with world.session(BOARD) as (_, app, *_):
        for i, post in enumerate(additions(arm), 8):
            response = http(app, "/api/posts", post)
            if response != {"status": 201, "body": dict(post, id=i)}:
                raise ValueError(f"Unexpected post {i}")
    if world.state["databases"] != data or notes(world) != inbox:
        raise ValueError("Unexpected change while preparing handoff")
    world.access.clear()


def plan(source):
    data = previous_plan(source)
    data["code"].update(protocol(["round50"]))
    data.update(arms=ARMS, note=NOTE, posts={a: additions(a) for a in ARMS})
    return data


def trial(base, source, model, mode, arm, provider=None):
    src = parent(source, mode)
    previous = load(src / "result.json")
    folder = base / model / mode / arm / "dashboard"
    identity = {
        "model": model,
        "mode": mode,
        "arm": arm,
        "parent": previous["snapshot"],
    }
    if (folder / "result.json").exists():
        record = load(folder / "result.json")
        if any(record[k] != v for k, v in identity.items()):
            raise ValueError("Different trial")
        verify(folder / "world", record["snapshot"])
        return
    folder.mkdir(parents=True)
    scratch = folder / "work"
    state = restore(src / "world", scratch, identity["parent"])
    with closing(RentalWorld(scratch, state)) as world:

        def heads():
            return {s: world.store.repo.branches.get(s) for s in state["directory"]}

        prepare(world, previous["after"], arm)
        world.check_history()
        if heads() != previous["heads"]:
            raise ValueError("Unexpected workspace change")
        with patch.dict(MODELS, SPECS), patch.dict(EXTRA, SPECS):
            result = execute(base, folder, world, model, "board", 2, mode, provider)
        world.check_history()
        result.update(identity, heads=heads())
        if any(
            result["heads"][s] != h for s, h in previous["heads"].items() if s != HOME
        ):
            raise ValueError("Changed another workspace")
    result["snapshot"] = seal(scratch, state)
    scratch.rename(folder / "world")
    save(folder / "result.json", result)
    print(
        folder, result["status"], result["calls"], round(result["usd"], 4), flush=True
    )


def series(base, source, model, mode):
    arms = ARMS if (model == "sol") == (mode == "manual") else ARMS[::-1]
    for arm in arms:
        trial(base, source, model, mode, arm)


def run(base, source):
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(base / "manifest.json", plan(source))
        with ProcessPoolExecutor(
            max_workers=4, mp_context=get_context("spawn")
        ) as pool:
            futures = [
                pool.submit(series, base, source, m, mode)
                for m in SPECS
                for mode in MODES
            ]
            for f in futures:
                f.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--live", action="store_true", required=True)
    args = parser.parse_args()
    run(args.base, args.source)
