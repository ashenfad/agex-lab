"""Rebuild pre-owner checkpoints without rerunning any model reviewer."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import run as prior
from fixture import CASES, NEXT, OWNER, files
from kvgit.errors import UnknownCommitError
from nontainer import Ref, conversation
from nontainer.recipes import Forge

from agex_lab.benchmark import ROOT
from agex_lab.communication import delivered
from agex_lab.pilot import load
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, seal, verify


def sources():
    for case in CASES:
        # Collapse identical empty inboxes. Include a silent control even
        # for the defective projects, to measure spontaneous maintenance.
        for context in ("control",) if case == "clean" else ("issue", "pr", "control"):
            for model in prior.SPECS:
                yield model, case, context


def rewind_copy(world, row):
    """Only called on a newly restored, unpublished staging copy.

    Keep the delegate tip exactly as offered. The original owner and Forge
    history after handoff must not remain reachable, even via ws-git log.
    """
    store = world.store
    repo = store.repo
    base, tip = Ref.parse(row["base"]), Ref.parse(row["head"])
    assert base.session == OWNER and tip.session.startswith(prior.REVIEWER + ".")
    repo.get_commit(tip.commit)
    if repo.branches.get(tip.session) != tip.commit:
        repo.branches.delete(tip.session, expected=repo.branches.get(tip.session))
        repo.branches.create(tip.session, at=tip.commit)
    previous = repo.branches.get(OWNER)
    forge = Forge(store, sessions=[OWNER])
    ledgers = [forge.ledger]
    if hasattr(forge, "ledger_for"):
        ledgers.append(forge.ledger_for(OWNER))
    for name in (OWNER, *ledgers, prior.REVIEWER):
        if repo.branches.get(name) is None:
            continue
        repo.branches.delete(name, expected=repo.branches.get(name))
    repo.branches.create(OWNER, at=base.commit)
    if not store.tags.info(row["tag"]):
        store.tags.add(
            tip,
            row["tag"],
            info={"base": row["base"], "result": row["head"], "summary": row["title"]},
        )
    repo.gc(min_age=0)
    try:
        repo.get_commit(previous)
    except UnknownCommitError:
        return
    raise ValueError("Later owner state still reachable")


def inspect_start(world, case, record):
    store = world.store
    with store.open(OWNER, root=ROOT, create=False) as ws:
        assert not ws.uncommitted
        assert prior.export_tree(ws) == {
            name: source.encode() for name, source in files(case).items()
        }
        assert list(conversation.index_of(ws).runs) == world.state["history"][OWNER]
        head = str(ws.ref)
    assert prior.records(world, OWNER) == record["offered"]
    assert delivered(store, [OWNER]) == record["notices"]
    return head


def prepare(archive, dest, model, case, context):
    folder = archive / model / case / context
    handoff = load(folder / "overnight.json")
    end = load(folder / "result.json")
    assert all(end[k] == v for k, v in handoff.items())
    assert (model, case, context) == tuple(handoff[k] for k in ("model", "case", "arm"))
    start = archive / "starts" / case
    verify(start, handoff["parent"])
    original = load(folder / "owner/input.json")
    assert original["prompt"] == NEXT
    offers = [r for r in handoff["offered"] if r["kind"] == "pr"]
    assert len(offers) == (context == "pr")
    with TemporaryDirectory(dir=dest.parent) as tmp:
        copy = Path(tmp) / "world"
        if offers:
            restore(folder / "world", copy, end["snapshot"])
            state = load(start / "state.json")
        else:
            state = restore(start, copy, handoff["parent"])
        assert state["history"][OWNER] == original["prior"]
        with closing(RentalWorld(copy, state)) as world:
            if offers:
                rewind_copy(world, offers[0])
            if handoff["offered"]:
                with world.store.open(prior.REVIEWER, root=ROOT):
                    pass
                with world.store.open(".forge", autocommit=False) as journal:
                    journal.cache[OWNER] = handoff["offered"]
                    journal.commit()
            for n in handoff["notices"].get(OWNER, []):
                world.store.inbox(OWNER).put(
                    n["text"], label=n["label"], kind="event", passive=True
                )
            head = inspect_start(world, case, handoff)
            if offers:
                assert head == offers[0]["base"]
        key = seal(copy, state)
        copy.rename(dest)
    return {
        "snapshot": key,
        "head": head,
        "notices": handoff["notices"],
        "offered": handoff["offered"],
        "original": handoff["parent"],
    }
