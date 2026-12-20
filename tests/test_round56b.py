"""Paired assignments must preserve histories, visibility and real Forge scope."""

import importlib
from pathlib import Path

import pytest


@pytest.fixture
def study(monkeypatch):
    sdk = pytest.importorskip("nontainer.recipes.proposals")
    if not hasattr(sdk, "project_files"):
        pytest.skip("Needs the project-scoped Forge recipe")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for sub in ("round51", "round53", "round54", "round55", "round56a", "round56b"):
        monkeypatch.syspath_prepend(str(root / sub))
    return importlib.import_module("run56b")


def test_randomized_pairs(study):
    rows = list(study.matrix())
    assert len(rows) == len(set(rows)) == 48
    assert rows == list(study.matrix())
    assert {r[3] for r in rows[::2]} == set(study.ACTIONS)
    for first, second in zip(rows[::2], rows[1::2], strict=True):
        assert first[:3] + first[-1:] == second[:3] + second[-1:]
        assert first[3] != second[3]


def test_owner_always_runs_and_grader_uses_pinned_snapshot(
    study, tmp_path, monkeypatch
):
    from audit56b import normalized
    from score56b import inspect_offer

    from agex_lab.pilot import load

    original = study.a.ScriptedRepair.run

    def scratch(self, session, task, *, budget=None):
        with self.world.store.open(session, root=study.ROOT, create=False) as ws:
            ws.files.write("/tmp/debug", "off project")
            ws.commit()
        return original(self, session, task, budget=budget)

    study.a.seed(tmp_path, "identity")
    monkeypatch.setattr(study.a.ScriptedRepair, "run", scratch)
    for mode in ("fixed", "drift"):
        inputs = []
        for arm in study.ACTIONS:
            row = ("sol", "identity", mode, arm, "a")
            study.trial(tmp_path, row, False)
            folder = tmp_path / "trials" / "-".join(row)
            result = load(folder / "result.json")
            review = load(folder / "review/input.json")
            owner = load(folder / "owner/input.json")
            assert len(review["prior"]) == 1 and len(owner["prior"]) == 2
            assert owner["prompt"] == study.NEXT
            assert load(folder / "outcome.json")["db_intact"]
            inputs.append((normalized({"input": review}, arm), owner, result["parent"]))
            if mode == "fixed":
                assert not result["notes"] and len(result["items"]) == 1
                continue
            item = result["items"][1]
            if arm == "issue":
                assert item["kind"] == "issue"
            else:
                ref, off = inspect_offer(folder / "world", result["snapshot"], item)
                assert not item["head"].endswith(item["snapshot"])
                assert ref.endswith(item["snapshot"])
                assert off == ["/tmp/debug"]
        assert inputs[0] == inputs[1]
