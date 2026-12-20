"""Seal already delivered work from a capped turn. Never run a model or resend."""

import argparse
import shutil
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .native_workplace import http
from .pilot import load
from .round45 import LIMIT
from .round45_review import branch
from .round46 import HOME, RentalWorld, queue
from .round47 import BOARD, prompt
from .runner import save
from .worlds.rental.scenario import DAY
from .worlds.snapshots import seal, verify


def archive(parent, folder):
    source = load(parent / "result.json")
    verify(parent / "world", source["snapshot"])
    (attempt,) = folder.glob("attempt-*")
    info = load(attempt / "turn.json")
    given = load(attempt / "input.json")
    trace = load(attempt / "trace.json")
    state = load(parent / "world/state.json")
    sid = info["sid"]
    arm = "board" if BOARD in state["directory"] else "notes"
    if (
        (folder / "result.json").exists()
        or info["status"] != "failed"
        or info["calls"] != LIMIT
        or info["error"] != f"the model made {LIMIT} calls without finishing the turn"
        or given["history"] != state["history"].get(sid, [])
        or given["prompt"] != prompt(arm, folder.name, sid)
        or given["sid"] != sid
        or trace["run_id"] != info["run"]
        or load(attempt / "work/state.json") != state
    ):
        raise ValueError("Not a capped turn from this parent")
    writes = [
        (target, row)
        for env, target, op, row in load(attempt / "access.json")
        if env == "live" and op == "put"
    ]
    if len(writes) != info["writes"] or any(t != BOARD for t, _ in writes):
        raise ValueError("Only board posts can be recovered")
    if writes:
        # Replay the logged append requests in an isolated copy of the
        # original board. Accept only byte-for-value identical row writes.
        with branch(parent) as scratch, scratch.session(BOARD) as (_, app, *_):
            for _, row in writes:
                body = {k: v for k, v in row.items() if k != "id"}
                result = http(app, "/api/posts", body)
                if (
                    result["status"] != 201
                    or result["body"] != dict(row, id=int(row["id"]))
                    or row["author"] != sid
                ):
                    raise ValueError("Could not reproduce board write")
                if row["id"] in state["databases"][BOARD]:
                    raise ValueError("Overwritten post")
                state["databases"][BOARD][row["id"]] = row
            if scratch.state["databases"] != state["databases"]:
                raise ValueError("Board replay mismatch")
    with TemporaryDirectory(dir=folder) as tmp:
        copy = Path(tmp) / "copy"
        shutil.copytree(attempt / "work", copy)
        with closing(RentalWorld(copy, state)) as world:
            if sid == HOME and folder.name == "first":
                world.register(HOME, "Daily operations")
                state["date"] = DAY
            state["history"][sid].append(info["run"])
            world.check_history()
            heads = {s: world.store.repo.branches.get(s) for s in state["directory"]}
            if (
                any(heads[s] != v for s, v in source["heads"].items() if s != sid)
                or queue(world) != info["pending"]
            ):
                raise ValueError("Peer state changed")
        info.update(
            heads=heads,
            parent=source["snapshot"],
            snapshot=seal(copy, state),
            attempt=attempt.name,
            recovered=True,
        )
        copy.rename(folder / "world")
        save(folder / "result.json", info)
        print(
            "Sealed capped turn",
            folder,
            "posts",
            len(writes),
            "pending",
            list(info["pending"]),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    archive(args.parent, args.folder)
