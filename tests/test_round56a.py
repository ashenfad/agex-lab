"""Exercise two real scheduler ticks, frozen offers and disposable Python."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def study(monkeypatch):
    if not hasattr(pytest.importorskip("nontainer.recipes"), "Forge"):
        pytest.skip("Needs the local Forge recipe")
    if (
        "subprocess"
        not in pytest.importorskip("nontainer").PythonConfig.__annotations__
    ):
        pytest.skip("Needs Nontainer with subprocess=True")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round53", "round54", "round55", "round56a"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run56")


def test_matched_conditions(study):
    rows = list(study.matrix())
    assert len(rows) == len(set(rows)) == 48
    for model, case, state, _, rep in rows:
        for arm in study.ARMS:
            assert (model, case, state, arm, rep) in rows


def test_two_nights(study, tmp_path):
    from agex_lab.pilot import load

    study.seed(tmp_path, "identity")
    starts = tmp_path / "starts" / "identity"
    notes = load(starts / "deferred.json")["notes"][study.BOT]
    assert len(notes) == 2 and all("pr view 1" in n["text"] for n in notes)
    assert all(study.FEEDBACK["identity"] not in n["text"] for n in notes)
    inputs = []
    for arm in study.ARMS:
        row = ("sol", "identity", "drift", arm, "a")
        study.trial(tmp_path, row, False)
        folder = tmp_path / "trials" / "-".join(row)
        first = load(starts / "review/trace.json")
        prompt = load(folder / "review/input.json")
        assert prompt["prior"] == [first["run_id"]]
        assert prompt["prompt"] is None
        inputs.append(prompt)
        result = load(folder / "result.json")
        old, new = result["items"]
        assert old["state"] == "closed" and new["state"] == "open"
        assert old["head"] != new["head"] and old["base"] != new["base"]
        study.owner(tmp_path, row, False)
        final = load(folder / "outcome.json")
        assert final["items"][1]["state"] == "merged" and final["db_intact"]
    assert inputs[1]["system"].count(study.FOLLOW) == 1
    inputs[1]["system"] = inputs[1]["system"].replace("\n" + study.FOLLOW, "")
    assert inputs[0] == inputs[1]


def test_virtual_call_in_ordinary_and_disposable_python(study, tmp_path):
    from agex_lab.worlds.snapshots import restore

    src = tmp_path / "initial"
    state = restore(src, tmp_path / "project", study.prepare(src, "conflict"))
    script = """import subprocess
out=subprocess.run(['ws-curl','-s','-w','%{http_code}','http://localhost/api/summary'], capture_output=True, text=True, check=True)
assert out.stdout.endswith('200'), out.stdout
print('checked')"""
    with (
        study.workspace(tmp_path / "project", state) as (world, forge),
        study.owner_client(world, forge) as bundle,
    ):
        ws = bundle[0]
        out = ws.run_python(script)
        assert not out.error and "checked" in out.stdout, out
        check = ws.terminal("ws-env run python - <<'PY'\n" + script + "\nPY")
        assert check and "checked" in check.stdout, check
        assert {env for env, *_ in world.access} == {"live", "test"}
