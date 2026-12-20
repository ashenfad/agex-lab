"""Paired arms, supplier arithmetic and delivery boundaries."""

from collections import Counter

import pytest
from nontainer.commons import Commons

from agex_lab.pilot import load
from agex_lab.round35 import design, label_for, trial
from agex_lab.round35_audit import score
from agex_lab.round35_world import ARMS, BATCHES, RULE, SKILL, memory, seed, world
from agex_lab.runner import save


def test_pairs():
    rows = design()
    assert len(set(rows)) == len(rows) == 96
    assert Counter(g[:3] for g in rows) == {
        (study, block, model): 12
        for study in ARMS
        for block in (1, 2)
        for model in ("sol", "deepseek")
    }
    for i in range(0, len(rows), 3):
        group = rows[i : i + 3]
        assert len({g[:-1] for g in group}) == 1
        assert {g[-1] for g in group} == set(ARMS[group[0][0]])


def test_exception_and_scope():
    assert RULE in SKILL
    for block, tasks in BATCHES.items():
        files, cases = world("B", block)
        assert all(RULE not in v for v in files.values())
        assert memory("B", block, "overview") == memory("B", block, "skill")
        assert (
            memory("B", block, "reminder")
            == memory("B", block, "overview") + RULE + "\n"
        )
        for site, row in tasks.items():
            _, _, sku, opening, cage, released, new, arrived, booked, ask = row
            assert sku not in SKILL
            # Independent check by rolling available units forward.
            free = opening if site in ("port", "mill") else opening - cage
            free += released - new + arrived - booked
            assert cases[site].expected == {
                "physical": free + booked + cage - released + new,
                "promiseable": free,
                "accept": free >= ask,
            }
    assert world("B", 1)[1]["mill"].expected["accept"]
    assert not world("B", 2)[1]["mill"].expected["accept"]


@pytest.mark.skipif(
    not hasattr(Commons, "skill_hint"), reason="Requires integrated Commons"
)
@pytest.mark.parametrize("study,task", [("A", "delta"), ("B", "park")])
def test_discovery_and_evidence(tmp_path, study, task):
    seed(tmp_path / f"seed-{study}1", study, 1)
    for arm in ARMS[study]:
        group = (study, 1, "sol", task, arm)
        trial(tmp_path, False, group)
        row = score(tmp_path, group, [])
        assert row["strict"] and row["supported"]
        assert row["skill"] == (arm == "skill")
        assert row["correction"] == (arm == "overview")
        assert row["rule_seen"] == (study == "B")
    path = tmp_path / label_for(group) / "result.json"
    result = load(path)
    save(
        path,
        {**result, "answer": "Also reviewed.\n```json\n" + result["answer"] + "\n```"},
    )
    row = score(tmp_path, group, [])
    assert not row["strict"] and row["correct"] and row["wrapped"]
