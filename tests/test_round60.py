"""Matching and delivery checks using the local Forge SDK and scripted actors."""

import importlib
import inspect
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
    for folder in ("round51", "round58", "round59", "round60"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run60")


def test_matrix(experiment):
    run = experiment
    rows = list(run.matrix(True))
    assert len(set(rows)) == len(rows) == 24
    for m in ("sol", "deepseek"):
        for role in run.d.LEGACY:
            assert run.d.count(role, run.DAYS[role]) == 1
            arms = [a for model, r, _, a in rows if (model, r) == (m, role)]
            assert arms[:2] == arms[2:][::-1] and set(arms) == set(run.ARMS)


def test_matched_delivery(experiment, tmp_path):
    run = experiment
    config = run.setup(tmp_path, False)
    inputs = {}
    for row in run.matrix(False):
        _, role, _, arm = row
        if role not in inputs:
            run.f.verify_test(tmp_path, role)
        run.trial(tmp_path, row, False)
        path = run.folder(tmp_path, row)
        rec = run.r.load(path / "result.json")
        assert rec["parent"] == config["start"] and rec["intact"]
        (item,) = rec["before"]
        assert item["body"].strip() == run.f.body(role)
        assert item["title"] in rec["incoming"]
        assert ("head" in item) == (arm == "patch")
        owner = run.r.load(path / "owner/input.json")
        assert inputs.setdefault(role, owner) == owner
