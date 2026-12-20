"""Offline checks for the local Forge and EnvironmentRunner spikes."""

import inspect
import re
from contextlib import closing

import pytest
from nontainer.commons import Commons
from nontainer.sessions import Sessions

from agex_lab.benchmark import ROOT
from agex_lab.worlds.rental.world import RentalWorld, initial

if not hasattr(pytest.importorskip("nontainer"), "EnvironmentRunner"):
    pytest.skip("Requires the local ws-env spike", allow_module_level=True)


@pytest.mark.parametrize("pr_run", [False, True])
def test_review_completed_answer(tmp_path, pr_run):
    from nontainer.recipes import Forge

    from agex_lab.worlds.rental.review import review_forge, reviewer_guidance

    if pr_run and "pr_run" not in inspect.signature(Forge.register).parameters:
        pytest.skip("Requires the local Forge candidate runner")

    class Repair:
        def run(self, session, task, *, budget=None):
            with world.store.open(session, root=ROOT, create=False) as child:
                child.files.write(
                    "app/api/items.py",
                    """from host import db
def get(req):
    return ["repair", len(db.rows())]
""",
                )
                child.files.write(
                    "tests/test_items.py",
                    """from host import call
def test_empty():
    assert call("items").json == ["repair", 0]
""",
                )
                child.index.commit("Fix listing")
            return "Repaired"

    with closing(RentalWorld(tmp_path, initial())) as world:
        world.register("reports", "Reports")
        world.register("elsewhere", "Events")
        live = {"original": {"id": "original"}}
        world.state["databases"]["reports"] = live.copy()
        with (
            world.store.open("elsewhere", root=ROOT) as other,
            world.store.open("night-owl", root=ROOT) as reviewer,
            closing(
                Commons(
                    world.store,
                    root=ROOT,
                    viewer="reports",
                    sessions=["reports", "elsewhere"],
                )
            ) as view,
            world.store.open("reports", root=ROOT, mounts=view.mounts) as owner,
            Sessions(reviewer, Repair(), inbox=reviewer.inbox()) as jobs,
        ):
            other.files.write("shared/events/ABOUT.md", "Events")
            other.files.write(
                "shared/events/service.toml",
                '[service]\nroutes=["POST /api/events", "GET /api/events"]',
            )
            other.files.write(
                "app/api/events.py",
                """from host import db
def post(req):
    db.put({"id":"scratch"})
    return []
def get(req):
    return [len(db.rows())]
""",
            )
            other.commit()
            view.register(owner)
            assert owner.terminal("ws-service use events")
            owner.files.write("app/api/items.py", "def get(req): return ['owner']")
            owner.files.write("tests/test_basic.py", "def test_basic(): assert True")
            owner.commit()
            forge = review_forge(world, "reports", "night-owl", view, pr_run=pr_run)
            forge.register(owner, merge=True)
            forge.register(reviewer, calls=jobs.calls)
            suite, http, repo = re.findall(r"`([^`]+)`", reviewer_guidance("reports"))
            assert "passed" in reviewer.terminal(suite).stdout
            assert "owner" in reviewer.terminal(http.replace("NAME", "items")).stdout
            assert repo == "-R reports"

            def run(source, command="ws-pytest -q"):
                return reviewer.terminal(f"ws-env run --from {source} {command}")

            def denied(source):
                result = run(source, "ls")
                assert not result and "Project unavailable" in result.stderr, result

            def repair(name, source):
                answer = jobs.ask(
                    "Repair", name=name, fork_from=source, inherit="fresh", wait=True
                )
                assert answer.ref, answer
                return str(answer.ref)

            denied("elsewhere")
            denied(repair("wrong", "elsewhere"))
            ref = repair("fix", "reports")
            child, commit = ref.split("@")
            assert run(child)
            with world.store.open("fix", root=ROOT) as unrelated:
                unrelated.files.write("app/api/items.py", "def get(req): return []")
                unrelated.commit()
                denied("fix")
            assert run(f"{child}@{commit[:10]}")
            probe = run(
                ref,
                """--copy-live python - <<'PY'
from host import call, db
print(call("items").json)
db.put({"id":"scratch"})
print(call("items").json)
PY""",
            )
            assert probe and probe.stdout.splitlines() == [
                "['repair', 1]",
                "['repair', 2]",
            ], probe
            http = run(ref, "ws-curl -f http://localhost/api/items")
            assert http and "repair" in http.stdout, http
            service = run(
                ref,
                """python - <<'PY'
from host import services
services.post("events", "/api/events", {})
print(services.get("events", "/api/events"))
PY""",
            )
            assert service and service.stdout.strip() == "[1]", service
            assert world.state["databases"]["elsewhere"] == {}
            assert run(ref)
            with world.store.open(child, root=ROOT, create=False) as later:
                later.files.write("app/api/items.py", "def get(req): return ['later']")
                later.commit()
                moved = str(later.ref)
            assert run(child)
            denied(moved)
            assert run(ref)
            assert reviewer.terminal(
                "ws-gh pr create --base reports --head fix -t Listing"
            )
            assert reviewer.terminal("ws-gh pr checks 1 -R reports")
            assert not owner.terminal("ws-gh pr checks 1")
            assert owner.terminal("ws-gh pr diff 1")
            assert owner.terminal("ws-gh pr checks 1")
            assert not owner.terminal(f"ws-env run --from {ref} ls")
            assert not reviewer.terminal("ws-gh pr run 1 -R reports -- true")
            if pr_run:
                result = owner.terminal("""ws-gh pr run 1 -- python - <<'PY'
from host import db, call, services
db.put({"id": "local"})
assert call("items").json == ["repair", 1]
services.post("events", "/api/events", {})
assert services.get("events", "/api/events") == [1]
PY""")
                assert result, result
                assert owner.terminal("ws-gh pr run 1 -- ws-pytest -q")
                assert world.state["databases"]["elsewhere"] == {}
            else:
                assert not owner.terminal("ws-gh pr run 1 -- true")
            assert (
                "owner"
                in run("reports", "ws-curl -f http://localhost/api/items").stdout
            )
            assert world.state["databases"]["reports"] == live
            assert {tuple(row[:2]) for row in world.access} == {
                ("test", "reports"),
                ("test", "elsewhere"),
            }
