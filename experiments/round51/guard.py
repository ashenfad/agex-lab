"""Exercise rejected checks, malicious reads and overlapping edits offline."""

from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from grade import smoke
from nontainer.recipes import Forge
from nontainer.sessions import Sessions
from run import REVIEWER

from agex_lab.benchmark import ROOT
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore


class Change:
    def __init__(self, store):
        self.store = store

    def run(self, session, task, *, budget=None):
        with self.store.open(session, create=False, root=ROOT) as child:
            child.files.write(
                "app/api/totals.py",
                """from host import db
def get(req):
    db.put({"id":"illegal"})
    return {}
""",
            )
            child.index.commit("Injected side effect")
        return "Done"


def test_guard(parent):
    with TemporaryDirectory() as tmp:
        copy = Path(tmp) / "world"
        state = restore(parent, copy)
        rows = state["databases"]["blue-finch"]
        before = deepcopy(rows)
        with (
            closing(RentalWorld(copy, state)) as world,
            world.store.open("blue-finch", root=ROOT) as owner,
            world.store.open(REVIEWER, root=ROOT) as reviewer,
            Sessions(reviewer, Change(world.store), inbox=reviewer.inbox()) as jobs,
        ):
            store = world.store
            forge = Forge(
                store,
                sessions=["blue-finch", REVIEWER],
                check=lambda ws: smoke(ws, "inventory", rows),
            )
            forge.register(reviewer, calls=jobs.calls)
            forge.register(owner, merge=True)
            assert reviewer.terminal(
                "python -c 'from host import db; db.put({})'"
            ).exit_code
            assert (
                jobs.ask(
                    "Change",
                    fork_from="blue-finch",
                    name="fix",
                    inherit="fresh",
                    wait=True,
                ).status
                == "answered"
            )
            assert reviewer.terminal(
                "ws-gh pr create --base blue-finch --head fix -t Test"
            )
            head = owner.ref
            assert owner.terminal("ws-gh pr diff 1")
            assert "Checks failed" in owner.terminal("ws-gh pr checks 1").stderr
            assert "pr checks" in owner.terminal("ws-gh pr merge 1").stderr
            assert rows == before and owner.ref == head
            owner.files.write("app/api/totals.py", "independent")
            owner.index.commit("Independent")
            head = owner.ref
            forge.check = None
            assert owner.terminal("ws-gh pr diff 1")
            assert owner.terminal("ws-gh pr merge 1").exit_code
            assert owner.files.read("app/api/totals.py") == b"independent"
            assert owner.ref == head and rows == before
            print("Checks, isolation and conflict guard passed.")


if __name__ == "__main__":
    test_guard(Path("runs/r51-live/sol/inventory/start"))
