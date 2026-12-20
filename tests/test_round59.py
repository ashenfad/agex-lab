"""Round 59 isolates the effect of unsolicited review on older endpoints."""

import importlib
import inspect
from contextlib import closing
from pathlib import Path

import pytest


@pytest.fixture
def experiment(monkeypatch):
    sdk = pytest.importorskip("nontainer.recipes")
    if (
        not hasattr(sdk, "Forge")
        or "pr_run" not in inspect.signature(sdk.Forge.register).parameters
    ):
        pytest.skip("Requires the local Forge owner probe grant")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round58", "round59"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run59")


def test_calendar_and_requests(experiment):
    run = experiment
    d = run.d
    assert list(run.stages("solo")) == [
        (day, r) for day, r in run.stages("curated") if r != "review"
    ]
    assert len(list(run.stages("solo"))) == 9
    assert d.count("reservations", 3) == 0 and d.count("reservations", 4) == 1
    assert set(d.ROLES) - set(d.LEGACY) == {"returns"}
    for role in d.ROLES:
        assert d.count(role, 4) == len(d.REQUESTS[role])
        for i, (_, prompt) in enumerate(d.REQUESTS[role]):
            if role in d.LEGACY:
                assert d.LEGACY[role] not in prompt.lower()
            for day in range(1, 5):
                assert (prompt in run.agenda(day)) == (i < d.count(role, day - 1))


def test_probes_and_pending_findings(experiment):
    from audit59 import flags
    from score59 import checks

    d = experiment.d
    expected = {
        "staffing": {"paid": 1470, "certified": 1140, "overtime": 90},
        "inventory": ["stk1", "stk2", "stk4"],
        "reservations": {"refunds": 5000},
    }
    for role, answer in expected.items():
        rows = d.DATA[role].values()
        assert any(
            name == d.LEGACY[role] and want == answer
            for name, _, _, want in checks(role, 0, rows)
        )
    grade = {
        "role": "staffing",
        "n": 1,
        "suite": {"pass": True},
        "errors": {"export": ["wrong"]},
        "view": {"failed": []},
        "intact": True,
    }
    assert flags(grade)["outstanding"] == {"export"}
    assert not flags(grade)["missing"]
    grade["errors"] = {}
    grade["witness"] = [["end date"]]
    grade["mutation"] = {"pass": False, "log": "Timeout"}
    assert not flags(grade)["protected"]
    grade["mutation"]["log"] = "AssertionError"
    assert flags(grade)["protected"] == {"export"}
    grade["view"]["failed"] = ["heading"]
    assert flags(grade)["missing"] == {"heading"}


def test_reviewer_can_probe_submitted_revision_and_owners_match(experiment, tmp_path):
    run = experiment
    d = run.d
    cfg = run.setup(tmp_path, False)
    paired = {}
    for arm in run.ARMS:
        run.lane(tmp_path, "sol", arm, False)
        previous = cfg["start"]
        notes = {}
        history = []
        for day, role in run.stages(arm):
            folder = run.path(tmp_path, "sol", arm, day, role)
            state = run.load(folder / "result.json")
            assert state["parent"] == previous and state["intact"]
            assert state["incoming"] == notes
            previous = run.verify(folder / "world", state["snapshot"])
            notes = state["notes"]
            if role == "review":
                assert run.load(folder / "review/input.json")["prior"] == history
                history.append(run.load(folder / "review/trace.json")["run_id"])
                if day == 1:
                    assert set(notes) == {d.SIDS["inventory"]}
                    dest = tmp_path / "probe"
                    restored = run.restore(folder / "world", dest, previous)
                    with (
                        closing(run.RentalWorld(dest, restored)) as world,
                        world.store.open(run.BOT, root=run.ROOT, create=False) as ws,
                    ):
                        run.forge_for(world).register(ws)
                        (proposal,) = state["after"]["inventory"]
                        checked = ws.terminal(
                            f"ws-env run --from {proposal['head']} ws-pytest -q"
                        )
                        assert checked and "1 passed" in checked.stdout
                continue
            inputs = run.load(folder / "owner/input.json")
            inputs.pop("prior")
            assert paired.setdefault((day, role), inputs) == inputs
            if day == 1 and role == "inventory" and arm == "curated":
                assert state["incoming"][d.SIDS[role]]
                assert state["after"][role][0]["state"] == "merged"
            if arm == "solo":
                assert not notes
    assert len(paired) == 9
