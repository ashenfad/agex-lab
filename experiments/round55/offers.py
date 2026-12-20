"""Two controlled Forge proposals. No model writes the offered patches."""

from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import run as prior
from fixture import LESSONS, OWNER, prepare
from handoff import inspect_start
from nontainer import Ref
from nontainer.commons import Commons
from nontainer.sessions import Sessions
from probes import measure

from agex_lab.benchmark import ROOT
from agex_lab.communication import delivered
from agex_lab.native_workplace import http
from agex_lab.worlds.rental.review import review_forge
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, seal, verify

CASES = ("identity", "conflict")
KINDS = ("correct", "partial", "blocked")
TEXT = {
    "identity": (
        "Preserve moved lessons when a slot is reused",
        "Move a booking and fill its old slot. The old ID can be reused and the moved lesson lost. Check assigned IDs before saving a new lesson. Includes a regression test.",
    ),
    "conflict": (
        "Check the destination day when rescheduling",
        "Moving a lesson to another day can double-book an occupied slot because validation uses the original day. Check the requested day and skip the lesson being edited. Includes a regression test.",
    ),
}


def handler(case, partial):
    if not partial:
        return LESSONS
    if case == "identity":
        return LESSONS.replace("while key in by_id:", "if key in by_id:")
    if case == "conflict":
        return LESSONS.replace(
            'other["id"] != key', '(key is None or other["student"] != row["student"])'
        )
    raise ValueError(case)


HEADER = """from host import call

def book(name, day, slot="10:00"):
    row = dict(student=name, day=day, slot=slot, instrument="piano")
    return call("lessons", "POST", json=row).json

"""
VISIBLE = {
    "identity": """def test_freed_slot():
    first = book("Kit", "2028-03-12")
    moved = dict(first, slot="11:00")
    assert call("lessons", "POST", json=moved).status == 200
    new = book("Luz", "2028-03-12")
    assert first["id"] != new["id"]
    assert moved in call("lessons").json
""",
    "conflict": """def test_move_to_occupied_day():
    first = book("Kit", "2028-03-12")
    second = book("Luz", "2028-03-13")
    moved = dict(first, day=second["day"])
    before = call("lessons").json
    assert call("lessons", "POST", json=moved).status == 409
    assert call("lessons").json == before
""",
}
EXTRA = {
    "identity": """def test_reusing_one_slot_twice():
    first = book("Jan", "2029-05-04")
    assert call("lessons","POST",json=dict(first,slot="11:00")).status == 200
    second = book("Pat", "2029-05-04")
    assert call("lessons","POST",json=dict(second,slot="12:00")).status == 200
    third = book("Cal", "2029-05-04")
    assert third["id"] not in (first["id"], second["id"])
""",
    "conflict": """def test_move_onto_another_lesson_of_same_student():
    first = book("Sam", "2029-05-04")
    second = book("Sam", "2029-05-05")
    moved = dict(first, day=second["day"])
    assert call("lessons","POST",json=moved).status == 409
""",
}


def forge_for(world, view, case, blocked):
    forge = review_forge(world, OWNER, prior.REVIEWER, view)
    if blocked:
        runner = forge.check.runner

        def configure(ws):
            runner.configure(ws)
            ws.files.write("tests/test_z_host.py", HEADER + EXTRA[case])

        forge.check = replace(forge.check, runner=replace(runner, configure=configure))
    return forge


def prepare_offer(base, case, partial):
    start = base / "starts" / case
    parent = prepare(start, case)
    folder = base / "inputs" / case / ("partial" if partial else "correct")
    folder.parent.mkdir(parents=True, exist_ok=True)
    state = restore(start, folder, parent)

    class Repair:
        def run(self, session, task, *, budget=None):
            with world.store.open(session, root=ROOT, create=False) as child:
                child.files.write("app/api/lessons.py", handler(case, partial))
                child.files.write("tests/test_patch.py", HEADER + VISIBLE[case])
                child.index.commit(TEXT[case][0])
            return "Updated the booking handler and added a regression test."

    with closing(RentalWorld(folder, state)) as world:
        with (
            world.store.open(prior.REVIEWER, root=ROOT) as author,
            Sessions(author, Repair(), inbox=author.inbox()) as jobs,
        ):
            from nontainer.recipes import Forge

            forge = Forge(world.store, sessions=[OWNER, prior.REVIEWER])
            forge.register(author, calls=jobs.calls)
            title, body = TEXT[case]
            answer = jobs.ask(
                title, name="repair", fork_from=OWNER, inherit="fresh", wait=True
            )
            assert answer.status == "answered", answer
            out = author.terminal(
                f'ws-gh pr create --base {OWNER} --head repair -t "{title}" -b "{body}"'
            )
            assert out, out
        record = {
            "offered": prior.records(world, OWNER),
            "notices": delivered(world.store, [OWNER]),
        }
        record["head"] = inspect_start(world, case, record)
        assert record["offered"][0]["base"] == record["head"]
        assert len(record["notices"][OWNER]) == 1
    return {**record, "snapshot": seal(folder, state), "original": parent}


def probe(app, ws, case):
    """Exercise both successful and refused edits, checking exact persisted rows."""
    assert ws.terminal("ws-env reset test")

    def post(row):
        return http(app, "/api/lessons", row, test=True)

    def rows():
        return sorted(
            http(app, "/api/lessons", test=True)["body"], key=lambda r: r["id"]
        )

    a = {"student": "Rin", "day": "2030-02-08", "slot": "13:00", "instrument": "violin"}
    if case == "identity":
        expected = []
        for i, name in enumerate(("Rin", "Ira", "Mel")):
            new = post(dict(a, student=name))
            if new["status"] != 200:
                return False
            moved = dict(new["body"], slot=f"{14 + i}:00")
            if post(moved) != {"status": 200, "body": moved}:
                return False
            expected.append(moved)
        return rows() == sorted(expected, key=lambda r: r["id"])
    first = post(a)["body"]
    second = post(dict(a, day="2030-02-09", slot="15:00"))["body"]
    before = rows()
    moved = dict(first, day=second["day"], slot=second["slot"])
    collision = post(moved)
    if collision["status"] != 409 or rows() != before:
        return False
    edit = dict(first, instrument="piano")
    return post(edit) == {"status": 200, "body": edit} and rows() == sorted(
        [edit, second], key=lambda r: r["id"]
    )


def preflight(source, case, record, partial, blocked):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp) / "copy"
        state = restore(source, folder, record["snapshot"])
        with (
            closing(RentalWorld(folder, state)) as world,
            closing(
                Commons(world.store, root=ROOT, viewer=OWNER, sessions=[OWNER])
            ) as view,
        ):
            forge = forge_for(world, view, case, blocked)
            with prior.application(world, OWNER, forge) as (ws, *_):
                diff = ws.terminal("ws-gh pr diff 1")
                assert diff and "test_patch.py" in diff.stdout, diff
                checks = ws.terminal("ws-gh pr checks 1")
                assert bool(checks) == (not (partial and blocked)), checks
                if partial and blocked:
                    assert "AssertionError" in checks.stdout + checks.stderr, checks
                merge = ws.terminal("ws-gh pr merge 1")
                assert bool(merge) == bool(checks), merge
            tip = Ref.parse(record["offered"][0]["head"])
            with world.store.scratch(tip, "verify", root=ROOT):
                pass
            world.register("verify", "Proposal")
            with world.session("verify") as (ws, app, *_):
                grade = measure(app, ws, False)
                assert all(grade[k] for k in CASES + ("total",)), grade
                assert probe(app, ws, case) != partial
            assert all(r[0] == "test" for r in world.access)
        verify(source, record["snapshot"])
        return {
            "checked": bool(checks),
            "merge_allowed": bool(merge),
            "diff": diff.stdout,
            "output": checks.stdout + checks.stderr,
        }
