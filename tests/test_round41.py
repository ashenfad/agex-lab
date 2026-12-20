"""Regression checks for scheduled reviews, reader isolation and shared costs."""

from itertools import product

import pytest

from agex_lab.pilot import load
from agex_lab.round31 import READERS
from agex_lab.round35 import label_for
from agex_lab.round36 import design
from agex_lab.round36_world import STATES, ruling
from agex_lab.round41 import STUDY, read, review, setup, snapshot, source
from agex_lab.round41_audit import exposure, score
from agex_lab.round41_review import costs
from agex_lab.runner import save


def test_matched_review_snapshots():
    order = design(STUDY)
    assert len(set(order)) == len(order) == 96
    for pos in range(0, len(order), 6):
        batch = order[pos : pos + 6]
        assert len({g[1:4] for g in batch}) == 1
        assert {(g[0], g[-1]) for g in batch} == set(
            product(STATES, ("before", *READERS))
        )


def test_review_once_before_readers(tmp_path):
    try:
        sources = setup(tmp_path)
    except ValueError as exc:
        if "recursive listing guidance" in str(exc):
            pytest.skip("Needs the recursive listing primer")
        raise
    save(tmp_path / "manifest.json", {"sources": sources})
    refs = sources["1"]["stale"]
    review(tmp_path, False, "stale", 1, "sol")
    after = snapshot(tmp_path, "stale", 1, "sol")
    result = load(after / "result.json")
    assert result["advanced"] and result["quiet"] and result["reviewed"] == ["cedar"]
    assert source(refs) in (after / "memory.md").read_text()
    before = snapshot(tmp_path, "stale", 1, "before")
    assert refs["pin"] in (before / "memory.md").read_text()
    for arm in ("before", "sol"):
        group = ("stale", 1, "deepseek", "port", arm)
        read(tmp_path, False, group)
        row = score(tmp_path, group, [], refs)
        assert row["bulletin_pin"] == (arm == "sol")
        assert row["correct"] and row["latest"] and row["evidence"]
    result_path = tmp_path / label_for(group) / "result.json"
    save(result_path, {**load(result_path), "usd": 1})
    with pytest.raises(ValueError, match="costs"):
        score(tmp_path, group, [], refs)
    (after / "memory.md").write_text("Changed after delivery")
    with pytest.raises(ValueError, match="watch"):
        score(tmp_path, group, [], refs)


def test_repeated_rule_in_memory_is_not_a_bulletin_read():
    result = {"kind": "tool_result", "content": ruling("stale", 1)}
    trace = {"messages": [{"parts": [result]}]}
    assert not exposure(trace, "stale", 1)[0]


def test_charge_once_and_omit_break_even_without_savings():
    def record(key, model, cost):
        return {key: model, "calls": cost, "input_tokens": cost, "usd": cost}

    readers = [
        record("arm", arm, cost)
        for arm, cost in (("before", 3), ("sol", 2), ("deepseek", 4))
        for _ in range(32)
    ]
    curators = [record("model", model, 5) for model in READERS for _ in range(4)]
    totals = {r["arm"]: r for r in costs(readers, curators) if r["metric"] == "calls"}
    assert totals["sol"]["combined"] == 84
    assert totals["sol"]["readers_per_review_to_break_even"] == 5
    assert totals["deepseek"]["readers_per_review_to_break_even"] is None
