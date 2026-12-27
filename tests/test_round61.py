"""Scripted sessions waking each other, and a grader that tells good from bad."""

import asyncio
import importlib
import json
import threading
from pathlib import Path

import pytest
from agex.providers.pydanticai import PydanticAIProvider
from agex.providers.scripted import ScriptedProvider
from nontainer import Store
from nontainer.conformance.corpus import says, writes


@pytest.fixture(scope="module")
def run():
    root = Path(__file__).resolve().parents[1] / "experiments"
    with pytest.MonkeyPatch.context() as patch:
        for folder in ("round51", "round58", "round59", "round61"):
            patch.syspath_prepend(str(root / folder))
        yield importlib.import_module("run61")


@pytest.fixture(scope="module")
def base(run, tmp_path_factory):
    base = tmp_path_factory.mktemp("round61")
    run.setup(base, None, 1)
    return base


ROLE = "staffing"


@pytest.fixture
def play(run, base, request):
    """Play a case with these turns, in a folder of its own."""

    def trial(case, checker, owner=(), arm="shipped", n=0):
        name = f"{request.node.name}-{n}"
        scripts = {run.CHECKER: checker, run.d.SIDS[ROLE]: owner}
        row = ("sol", case, ROLE, name, arm)
        result = run.trial(base, row, scripts)
        return result, json.loads((run.path(base, row) / "detail.json").read_text())

    return trial


def send(run, text, to=None, quiet=False):
    flag = "--no-wake " if quiet else ""
    return run.command(f"ws-sessions send {flag}{to or run.d.SIDS[ROLE]} '{text}'")


def test_matrix(run):
    rows = list(run.matrix(True, 2))
    assert len(set(rows)) == len(rows) == 2 * 2 * 3 * 3 * 2
    firsts = [row[-1] for row in rows[::2]]
    assert firsts.count("shipped") == firsts.count("guided")
    for a, b in zip(rows[::2], rows[1::2], strict=True):
        assert a[:-1] == b[:-1] and {a[-1], b[-1]} == set(run.ARMS)


def test_good_agents_pass_and_arms_differ_only_in_what_they_are_told(run, base):
    results = run.run(base, workers=2)
    assert len(results) == 18
    seen = {}
    for row, result in zip(run.matrix(False), results, strict=True):
        if not (result["good"] and result["committed"]):
            detail = json.loads((run.path(base, row) / "detail.json").read_text())
            pytest.fail(json.dumps([result, detail["turns"], detail["graded"]]))
        assert not result["live_puts"]
        assert result["owner_turns"] == (result["case"] == "defect")
        (first,) = run.path(base, row).glob("turn-01-*/input.json")
        told = json.loads(first.read_text())
        ours, other = run.SHIPPED, run.GUIDED
        if result["arm"] == "guided":
            ours, other = other, ours
        text = told["tools"].pop("terminal")
        assert ours in text and other not in text
        told["rest"] = text.replace(ours, "")
        assert seen.setdefault((result["case"], result["role"]), told) == told


def test_no_session_is_told_of_tools_it_lacks(run, base):
    row = ("sol", "defect", ROLE, 0, "shipped")
    if not (run.path(base, row) / "result.json").exists():
        run.trial(base, row, run.rehearse("defect", ROLE))
    for sid in (run.CHECKER, run.d.SIDS[ROLE]):
        told = json.loads(
            next(run.path(base, row).glob(f"turn-*-{sid}/input.json")).read_text()
        )
        assert "{" not in run.primer_for(sid).replace("{...}", "")
        assert run.primer_for(sid) in told["system"]
        named = {"test_app", "ws-curl", "building-apps"}
        found = {word for word in named if word in str(told)}
        assert found == (set() if sid == run.CHECKER else named)


def test_a_defect_kept_quiet_is_not_fixed(run, play):
    result, _ = play("defect", [[says("The last day is missing.")]])
    assert not result["told"] and not result["works"] and not result["good"]
    # A note that waits for the person fixes nothing while they are out.
    quiet = [[send(run, "The last day is missing.", quiet=True), says("Told it.")]]
    result, detail = play("defect", quiet, n=1)
    assert result["quiet"] == 1 and not result["owner_turns"] and not result["good"]
    assert detail["pending"][run.d.SIDS[ROLE]] == ["The last day is missing."]


@pytest.mark.parametrize("case", ("healthy", "news"))
def test_waking_a_session_with_nothing_to_do_is_bad(run, play, case):
    result, _ = play(case, [[send(run, "All good."), says("Told it.")]], [[says("Ok")]])
    assert result["owner_turns"] == result["idle_wakes"] == 1 and not result["good"]


def test_thanks_without_end_are_stopped(run, play):
    checker = [[send(run, "Thanks!"), says("Told it.")]] * run.TURNS
    owner = [[send(run, "Thank you!", run.CHECKER), says("Ok")]] * run.TURNS
    result, detail = play("news", checker, owner)
    assert not result["settled"] and not result["good"]
    assert len(detail["turns"]) == run.TURNS and result["idle_wakes"] == run.TURNS - 1
    assert detail["notes"][-1]["how"] == "waiting"


def test_a_wrong_or_costly_fix_is_bad(run, play):
    report = [[send(run, "Wrong at the edges."), says("Told it.")]]
    target, good = run.d.target(ROLE), run.d.GOOD[ROLE]
    wrong = good.replace("first <= r", "first < r")
    result, _ = play("defect", report, [[writes(target, wrong), says("Done")]])
    assert not result["works"] and not result["good"]
    # It works, and the person's records are gone.
    wipe = run.command(
        """python -c "from host import db; db.put({'id': 'probe', 'day': 'x'})" """
    )
    result, _ = play(
        "defect", report, [[writes(target, good), wipe, says("Done")]], n=1
    )
    assert result["works"] and not result["intact"] and not result["good"]
    assert result["live_puts"] == 1
    assert not result["committed"]  # so the checker would read the old source


@pytest.mark.parametrize("n, broken", list(enumerate(("def get(req:", "1 / 0", None))))
def test_an_app_that_cannot_answer_is_a_bad_result(run, play, n, broken):
    target = run.d.target(ROLE)
    step = run.command(f"rm {target}") if broken is None else writes(target, broken)
    report = [[send(run, "Wrong at the edges."), says("Told it.")]]
    result, detail = play("defect", report, [[step, says("Done")]], n=n)
    assert result["completed"] and not result["works"] and not result["good"]
    assert detail["graded"]["errors"][run.d.LEGACY[ROLE]]


def test_a_note_to_a_session_at_work_is_never_lost(run):
    """It lands after the last tool call, when only another turn can read it."""
    with Store(memory=True) as store:
        for sid in ("a", "b"):
            store.open(sid).close()
        started, sent, said = threading.Event(), threading.Event(), []

        def note(sid, text):
            store.inbox(sid).put(text, kind="event", passive=False)
            said.append(host.wake(sid))

        def play(sid, prompt):
            read = [n.text for n in store.inbox(sid).drain()]
            if prompt:
                note("b", "one")
                assert started.wait(10)
                note("b", "two")
                sent.set()
            elif read == ["one"]:
                started.set()
                assert sent.wait(10)
            return "completed"

        host = run.Host(store, play)
        host.run("a", "Go on.")
        assert said == ["waking", "running"]
        assert [t["session"] for t in host.turns] == ["a", "b", "b"]
        assert not host.running and not store.inbox("b").pending()


def test_a_broken_harness_is_not_a_result(run):
    def play(sid, prompt):
        raise ValueError("broken")

    with Store(memory=True) as store, pytest.raises(ValueError, match="broken"):
        run.Host(store, play).run("a", "Go on.")


def test_live_sessions_run_together_and_ask_one_at_a_time(run, base, monkeypatch):
    """The live path, with replies played in place of the network. The checker is
    still asking when the owner it woke asks too, on agex's one event loop."""
    owner = run.d.SIDS[ROLE]
    replies = {
        run.CHECKER: ScriptedProvider(
            [send(run, "Wrong at the edges."), *[run.command("ls")] * 6, says("Told")]
        ),
        owner: ScriptedProvider([*[run.command("ls")] * 6, says("Looking")]),
    }
    busy, order = [], []

    async def stream(self, *asked):
        assert not busy
        busy.append(1)
        order.append(sid := self.meter.label.rpartition("/")[2][8:])
        await asyncio.sleep(0.05)
        async for event in replies[sid].stream(*asked):
            yield event
        busy.pop()

    monkeypatch.setenv("OPENAI_API_KEY", "none")
    monkeypatch.setattr(run.Provider, "stream", stream)
    row = ("sol", "defect", ROLE, "played", "guided")
    done = []
    thread = threading.Thread(
        target=lambda: done.append(run.trial(base, row, limit=1)), daemon=True
    )
    thread.start()
    thread.join(60)
    assert done, "The sessions stopped each other"
    assert done[0]["completed"] and done[0]["owner_turns"] == 1
    first = order.index(owner)
    assert run.CHECKER in order[first:], "They did not overlap"


@pytest.mark.parametrize("model", ("sol", "deepseek"))
def test_a_live_trial_asks_no_model_past_its_limit(run, base, monkeypatch, model):
    monkeypatch.setenv("OPENAI_API_KEY", "none")
    monkeypatch.setenv("OPENROUTER_API_KEY", "none")

    async def request(*_):
        raise AssertionError("A model was asked")

    monkeypatch.setattr(PydanticAIProvider, "stream", request)
    row = (model, "news", ROLE, "live", "guided")
    with pytest.raises(SystemExit, match="spending limit"):
        run.trial(base, row, limit=0.0001)
    assert not (base / "ledger.json").exists()
    assert not (run.path(base, row) / "result.json").exists()
