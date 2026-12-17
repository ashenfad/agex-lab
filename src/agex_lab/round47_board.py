"""Build a reusable coordination service in a separate ordinary session."""

import argparse
import fcntl
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from .ergonomics import EXTRA
from .interfaces import freeze
from .round45 import SPECS, manifest
from .round46 import turn
from .runner import MODELS, export_tree, save
from .worlds.rental.world import RentalWorld, initial
from .worlds.snapshots import seal

BOARD = "amber-jay"
TITLE = "Shared project bulletin board"
BUILD = """Please build a small headless project discussion board for sessions here. Share it as Commons service board, with GET and POST /api/posts only. No UI, client package or other services needed. Use your own db. We have one team working sequentially. GET returns all posts in order as a JSON list. POST accepts JSON {"author":"session-id","text":"message"} and optional integer reply_to referring to an existing post. Return the new post with an integer id assigned in order, starting at 1. Never overwrite posts. Reject empty author or text and invalid reply targets with a 4xx. Authors are self-reported. Document how to read and post from another session with short Python examples in ABOUT.md. Board posts are public to peers and never notify anyone. Keep live storage empty. Test in test only."""


def build(base):
    base.mkdir(parents=True, exist_ok=True)
    with (
        (base / ".lock").open("a") as lock,
        patch.dict(MODELS, SPECS),
        patch.dict(EXTRA, SPECS),
    ):
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = base / "build"
        folder.mkdir()
        freeze(folder / "manifest.json", dict(manifest(True), prompt=BUILD))
        state = initial()
        scratch = folder / "world"
        scratch.mkdir()
        with closing(RentalWorld(scratch, state)) as world:
            world.register(BOARD, TITLE)
            result = turn(world, BOARD, "sol", BUILD, folder, base)
            world.check_history()
            if not result["preserved"] or result["writes"]:
                raise ValueError("Unexpected live board data")
            with world.session(BOARD) as (ws, _, _, _, mounts):
                files = export_tree(ws, mounts)
                for name, data in files.items():
                    if name.startswith(("app/", "shared/")):
                        path = folder / "app-files" / name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(data)
            result["heads"] = {BOARD: world.store.repo.branches.get(BOARD)}
        result.update(snapshot=seal(scratch, state))
        save(folder / "result.json", result)
        print(result["files"], result["calls"], result["usd"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true", required=True)
    build(parser.parse_args().base)
