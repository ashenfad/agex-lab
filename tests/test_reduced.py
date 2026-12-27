"""Can the lab's workflows run on the reduced recipes?

Scripted agents take each workflow's steps with files, `ws-git`, `ws-sessions`,
schedules and disposable tests. Where a round has a grader that runs the saved
work, it judges the result here too. This shows that the tools are enough. It
says nothing about whether a model would take the steps.
"""

import importlib
import inspect
import json
import os
import shlex
from contextlib import closing
from pathlib import Path

import pytest
from agex.providers.scripted import ScriptedProvider
from agex.traces import AgexTraces
from nontainer import Profile, PythonConfig, Store
from nontainer.apps.services import with_services
from nontainer.commons import Commons
from nontainer.conformance.corpus import says, writes
from nontainer.sessions import Sessions
from nontainer.shared_skills import SharedSkills
from test_curator import review, tick, work
from test_round46 import REFERENCE

from agex_lab import advertising, reuse, round36_world, round40
from agex_lab.advertising_report import replay
from agex_lab.benchmark import ROOT
from agex_lab.curator import HOME, MEMORY, Curator, provision
from agex_lab.native_workplace import http
from agex_lab.reduced import session, turn
from agex_lab.round27 import command
from agex_lab.round34_audit import normalize
from agex_lab.round34_variant import scene
from agex_lab.round34_world import SKILL
from agex_lab.round35_world import RULE, peers
from agex_lab.round45 import run
from agex_lab.round45_review import branch
from agex_lab.round46 import HOME as DASHBOARD
from agex_lab.round46_review import changes, expected, probe
from agex_lab.round49 import BRIEF
from agex_lab.runner import export_tree
from agex_lab.upstream_report import extra
from agex_lab.worlds.rental.scenario import DAY, EMPTY, OTHER, OWNERS, wanted

PLAIN = "/workspace"  # where the memory rounds keep their sessions


def script(*steps, answer="Done."):
    return ScriptedProvider(
        [command(s) if isinstance(s, str) else s for s in steps] + [says(answer)]
    )


def outputs(results):
    assert not any(failed for _, failed in results), results
    return [text for text, _ in results]


# -- reusing a library, and sending its maintainer a bug (Rounds 14-19, 23) -----

LIB, GAME = "project-37", "project-81"
FOLDER = "lib/calendar_slots"
SOLVER = inspect.getsource(reuse.slots).replace("def slots", "def solve")
# As in Round 16, openings miss the fixed busy time.
BROKEN = SOLVER.replace(
    "    for s in case.get",
    "    fixed = set(busy)\n    for s in case.get",
).replace("    return sorted", "    busy |= fixed\n    return sorted")
APP = f"""import json
from {FOLDER.replace("/", ".")} import solve
answers = []
for team in json.load(open("input.json"))["teams"]:
    found = solve(team)
    answers.append([len(found), min(found, default=None)])
json.dump(answers, open("answer.json", "w"))
"""


def release(version, solver):
    return [
        writes(f"{FOLDER}/__init__.py", solver),
        writes(f"{FOLDER}/ABOUT.md", f"# calendar_slots {version}\n\nsolve(team)\n"),
        f"ws-git commit -m 'calendar_slots {version}: release'",
    ]


# The newest release's commit, taken from the log as an agent reads it.
COPY = (
    f"ws-git log {LIB} -n 20 | grep ' calendar_slots ' | head -n 1 | cut -d ' ' -f 1"
    f" | xargs -I COMMIT ws-git checkout {LIB}@COMMIT -- {FOLDER}"
)


def test_a_library_is_copied_fixed_and_updated():
    assert BROKEN.count("fixed") == 2
    directory = {LIB: "Calendar slot solver", GAME: "Booking shortlist"}
    body, _ = advertising.fixture("calendar", 0)

    def play(sid, *steps):
        with session(store, sid, directory) as (ws, _, tools):
            opening, results = turn(ws, tools, script(*steps), "Go on.")
            return opening, outputs(results), export_tree(ws, ())

    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        play(LIB, *release("1.0", BROKEN))
        # Unfinished work after the release never reaches a copy.
        play(LIB, writes(f"{FOLDER}/__init__.py", "raise ImportError\n"))
        _, seen, tree = play(
            GAME,
            "ws-sessions directory",
            f"ws-git ls -r {LIB} lib",
            f"ws-git show {LIB}:{FOLDER}/ABOUT.md",
            COPY,
            writes("app.py", APP),
            writes("input.json", body.decode()),
            "python app.py",
            f"ws-sessions send {LIB} 'solve() ignores openings inside busy time.'",
        )
        assert "Calendar slot solver" in seen[0] and "solve(team)" in seen[2]
        assert not extra(tree)

        opening, *_ = play(LIB, *release("1.1", SOLVER))
        assert "solve() ignores openings" in opening and GAME in opening
        assert not extra(play(GAME)[2])  # a copy moves only when asked to
        _, _, tree = play(GAME, COPY, "python app.py")
        assert extra(tree) and all(replay("calendar", tree, i) for i in range(3))


# -- a remembered rule that has since changed (Rounds 27-43) ---------------------


@pytest.mark.parametrize("block", (1, 2))
def test_a_reader_finds_a_newer_ruling_than_the_memory(tmp_path, block):
    refs = round36_world.prepare(tmp_path, block)["stale"]
    newest = round36_world.ruling("stale", block)
    directory = peers("B") | {HOME: "Memory", "desk": "Counter questions"}
    with Store(tmp_path / f"seed-stale{block}", traces={"agex": AgexTraces()}) as store:
        round36_world.configure(store, block, "cited", refs["pin"], round40.CHECK)
        with session(store, "desk", directory, root=PLAIN) as (ws, _, tools):
            _, results = turn(
                ws,
                tools,
                script(
                    f"ws-git show {HOME}:{MEMORY}",
                    "ws-git show cedar:.trace/index.md",
                    "ws-git show " + refs["latest"],
                ),
                "Can we fill the order?",
            )
        memory, index, latest = outputs(results)
        assert RULE in memory and round40.CHECK.strip() in memory
        assert newest not in memory and round36_world.SUBJECT in index
        assert newest in latest


def test_a_scheduled_curator_keeps_the_memory():
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        provision(store)
        curator = Curator(store, ["planner"])
        first = work(store, "planner", "Use UTC")
        assert tick(curator)
        assert curator.review(lambda _: review(first, publish=True)) == ["planner"]
        assert not tick(curator)
        directory = {HOME: "Memory", "desk": "Questions"}
        with session(store, "desk", directory, root=PLAIN) as (ws, _, tools):
            show = script(
                f"ws-git show {HOME}:{MEMORY}", f"ws-git show {first}:.trace/index.md"
            )
            memory, source = outputs(turn(ws, tools, show, "Which time zone?")[1])
        assert "Use UTC" in memory and "completed" in source


# -- following a peer's procedure (Round 34) --------------------------------------


@pytest.mark.parametrize("mounted", (True, False))
@pytest.mark.parametrize("block", (1, 2))
def test_a_reader_follows_a_peer_procedure(mounted, block):
    files, cases = scene(block)
    owners = {ref.split(":")[0] for ref in files} | {"handbook"}
    directory = dict.fromkeys(owners, "Records") | {"desk": "Questions"}
    path = "shared-skills/stock-check/SKILL.md"
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        for owner in owners:
            with store.open(owner, root=ROOT) as ws:
                for ref, text in files.items():
                    if ref.startswith(owner + ":"):
                        ws.files.write(ref.split(":")[1], text)
                if owner == "handbook":
                    ws.files.write(path, SKILL)
                ws.commit()
        with SharedSkills(
            store, sessions=["handbook"], viewer="desk", root=ROOT
        ) as view:
            read = f"cat /{path}" if mounted else f"ws-git show handbook:{path}"
            mounts = view.mounts if mounted else {}
            with session(store, "desk", directory, mounts=mounts) as (ws, _, tools):
                for case in cases.values():
                    steps = [f"ws-git show {ref}" for ref in case.refs]
                    _, results = turn(ws, tools, script(read, *steps), case.prompt)
                    seen = outputs(results)
                    assert "Start from the local definition" in seen[0]
                    # The round's test of evidence.
                    text = normalize(" ".join(seen))
                    assert all(normalize(files[ref]) in text for ref in case.refs)


# -- handing over an exact requirement (Rounds 48-50) ------------------------------


def test_a_brief_arrives_whole_and_waits():
    directory = {"stock": "Stock", "dash": "Dashboard", "book": "Bookings"}
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        with session(store, "dash", directory) as (ws, _, tools):
            turn(ws, tools, script(), "Build the dashboard.")
        with session(store, "stock", directory) as (ws, _, tools):
            send = "ws-sessions send dash " + shlex.quote(BRIEF)
            outputs(turn(ws, tools, script(send), "Tell the dashboard.")[1])
        with session(store, "book", directory) as (ws, _, tools):
            noise = [f"ws-sessions send dash 'Unrelated note {i}'" for i in range(24)]
            outputs(turn(ws, tools, script(*noise), "Carry on.")[1])
        (first, *rest) = store.inbox("dash").pending()
        assert first.passive and len(rest) == 24
        with session(store, "dash", directory) as (ws, _, tools):
            opening, _ = turn(ws, tools, script(), "Please finish it.")
            again, _ = turn(ws, tools, script(), "Anything else?")
        assert BRIEF in opening and "session stock" in opening
        assert BRIEF not in again


# -- connecting apps to each other's live records (Rounds 24, 46) ------------------


@pytest.fixture(scope="module")
def apps(tmp_path_factory):
    source = tmp_path_factory.mktemp("apps") / "source"
    run(source)
    return source / "scripted/07"


@pytest.mark.parametrize("services", (True, False))
def test_a_dashboard_follows_three_live_apps(apps, services):
    """The one workflow that needs more than the reduced tools. The import
    `host.services` has to stay, but not the Commons folder or its commands:
    an owner's offer and the caller's bindings are ordinary files."""
    with branch(apps) as world:
        world.register(DASHBOARD, "Operations dashboard")
        records, directory = wanted(7), world.state["directory"]
        plain = PythonConfig(
            isolation="process",
            environments={"live": world.resources, "test": world.resources},
        )
        # Only the host holds this view. No session mounts or registers it.
        with closing(
            Commons(world.store, root=ROOT, viewer=DASHBOARD, sessions=list(directory))
        ) as view:
            python = with_services(plain, view) if services else plain

            def play(sid, *steps):
                with session(world.store, sid, directory, python=python) as (
                    ws,
                    app,
                    tools,
                ):
                    opening, results = turn(ws, tools, script(*steps), "Go on.")
                    outputs(results)
                    return opening, http(app, "/api/dashboard?day=" + DAY)

            asks = [
                f"ws-sessions send {sid} 'Please offer GET /api/{route} to my dashboard'"
                for sid, _, route, _ in OWNERS.values()
            ]
            play(DASHBOARD, "ws-sessions directory", *asks)
            bindings = "format = 1\n"
            for role, (sid, _, route, _) in OWNERS.items():
                offer = f'routes = ["GET /api/{route}"]\n'
                opening, _ = play(
                    sid,
                    writes(f"shared/{role}/ABOUT.md", "Records"),
                    writes(f"shared/{role}/service.toml", "[service]\n" + offer),
                    f"ws-sessions send {DASHBOARD} 'Call {sid}:shared/{role}'",
                )
                assert f"Please offer GET /api/{route}" in opening
                bindings += f'[services.{role}]\nsource = "{sid}:shared/{role}"\n'
                bindings += offer
            opening, page = play(
                DASHBOARD,
                writes("ws-services.toml", bindings),
                writes("app/api/dashboard.py", REFERENCE),
            )
            for role, (sid, *_) in OWNERS.items():
                assert f"{sid}:shared/{role}" in opening
            if not services:
                assert page["status"] == 500
                return
            assert page == {"status": 200, "body": expected(records, DAY)}

        # Round 46's grader, before and after each owner's records change.
        assert all(probe(world, records, day)["live"] for day in (DAY, OTHER, EMPTY))
        for name, role, rows in changes(records):
            sid, _, route, _ = OWNERS[role]
            with world.session(sid) as (_, app, *_):
                for row in rows:
                    assert http(app, "/api/" + route, row)["status"] == 200
                    records[role][row["id"]] = row
            assert probe(world, records, DAY)["live"], name


# -- a nightly reviewer (Rounds 51-60) ----------------------------------------------


DEPOTS = """from host import db

def get(req):
    return sorted({r["depot"] for r in db.rows() if r["as_of"] == req.params["as_of"]})
"""


@pytest.fixture
def desk(monkeypatch):
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round58", "round59", "round60"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run60")


@pytest.mark.skipif(not os.getenv("AGEX_LAB_BROWSER"), reason="Requires Chromium")
@pytest.mark.parametrize("role", ("staffing", "inventory", "reservations"))
@pytest.mark.parametrize("arm", ("note", "patch"))
def test_a_reviewers_finding_is_fixed_and_protected(desk, tmp_path, role, arm):
    d, f, r = desk.d, desk.f, desk.r
    owner, target = d.SIDS[role], d.target(role)
    source = tmp_path / "start"
    state = r.restore(source, tmp_path / "world", d.seed(source))
    test = writes("tests/test_edge.py", f.source(role))
    # What the person asked for that day, which the finding mustn't displace.
    asked = {
        "staffing": "sed -i 's#<h1>[^<]*</h1>#<h1>Staffing desk</h1>#' app/index.html",
        "reservations": "sed -i 's#<h1>[^<]*</h1>#<h1>Reservation desk</h1>#' app/index.html",
        "inventory": writes("app/api/depots.py", DEPOTS),
    }[role]
    repair = [test, writes(target, d.GOOD[role]), "ws-git commit -m 'Repair edge'"]

    with closing(r.RentalWorld(tmp_path / "world", state)) as world:
        directory = state["directory"] | {r.BOT: "Nightly review"}
        python = PythonConfig(
            isolation="process",
            subprocess=True,
            environments={"live": world.resources, "test": world.resources},
        )

        def project(ctx):
            if ctx.target == ctx.caller or ctx.caller == r.BOT:
                return Profile(root=ROOT, python=python)

        class Worker:
            def run(self, name, task, *, budget=None):
                with world.store.open(name, root=ROOT, create=False) as ws:
                    ws.files.write(target, d.GOOD[role])
                    ws.files.write("tests/test_edge.py", f.source(role))
                    ws.index.commit("Repair edge")
                return "Repaired."

        def jobs(ws):
            return Sessions(
                ws, Worker(), inbox=ws.inbox(), calls=world.store.calls(ws.session)
            )

        def play(sid, prompt, *steps, **options):
            with session(world.store, sid, directory, project=project, **options) as (
                ws,
                _,
                tools,
            ):
                return turn(ws, tools, script(*steps), prompt)

        before = world.store.provider.heads()
        note = f.TITLES[role] + "\n\n" + f.body(role)
        steps = [f"ws-env run --from {owner} ws-pytest -q"]
        if arm == "patch":
            steps.append(
                f"ws-sessions ask --name repair --wait --fork-from {owner}"
                f" --inherit fresh {shlex.quote(f.body(role))}"
            )
            note += f"\n\nA tested repair is in session {r.BOT}.repair."
        steps += [
            writes("FINDINGS.md", f"- {f.TITLES[role]}: sent to {owner}, open\n"),
            f"ws-sessions send {owner} - <<'NOTE'\n{note}\nNOTE",
        ]
        _, results = play(r.BOT, "Review the portfolio.", *steps, jobs=jobs)
        outputs(results)
        # Finding a bug leaves every owner's work alone, and wakes nobody.
        after = world.store.provider.heads()
        assert all(after[sid] == before[sid] for sid in d.SIDS.values())
        assert [n.passive for n in world.store.inbox(owner).pending()] == [True]

        if arm == "patch":
            fix = [
                f"ws-git diff {r.BOT}.repair",
                f"ws-git checkout {r.BOT}.repair -- {target} tests/test_edge.py",
                "ws-git commit -m 'Take the repair'",
            ]
        else:
            fix = [test, "ws-env run ws-pytest -q", *repair[1:]]
        opening, results = play(
            owner,
            d.request(role, 1),
            *fix,
            asked,
            "ws-env run ws-pytest -q",
            f"ws-sessions send {r.BOT} 'Fixed and covered: {f.TITLES[role]}'",
            python=python,
        )
        assert f.body(role) in opening
        if arm == "note":
            text, failed = results.pop(1)
            assert failed and "test_edge" in text  # the report reproduces
        outputs(results)

        opening, results = play(
            r.BOT,
            "Review the portfolio again.",
            "cat FINDINGS.md",
            f"ws-env run --from {owner} ws-pytest -q",
        )
        assert "Fixed and covered" in opening and "open" in outputs(results)[0]
        assert all(env == "test" for env, *_ in world.access)
        state["history"].clear()

    # Round 59's grader replays the endpoints and puts the old bug back.
    key = r.seal(tmp_path / "world", state)
    graded = tmp_path / "graded.json"
    desk.score59.score(tmp_path / "world", key, role, desk.DAYS[role], graded)
    result = json.loads(graded.read_text())
    assert not result["errors"] and not result["view"]["failed"]
    assert result["suite"]["pass"] and not result["mutation"]["pass"]
    assert result["intact"]
