"""Information and budget boundaries for the matched skill trial."""

import json

import pytest

from agex_lab.pilot import load
from agex_lab.round24 import TARGET
from agex_lab.round30_models import Meter
from agex_lab.round34 import ARMS, fixture, trial
from agex_lab.round34_audit import score
from agex_lab.round34_review import extract
from agex_lab.round34_variant import scene
from agex_lab.round34_world import CASES, FILES, SKILL
from agex_lab.runner import save


def test_delta_reconstruction():
    # Verify the decision using free-stock deltas, independent of the
    # closing physical minus unavailable method in the reference answer.
    opening_free = 4 * 2
    closing_free = opening_free + (3 - 1) - 2 - 2 + 1 + 2
    assert CASES["delta"].expected == {
        "physical": closing_free + 1 + 1 + 2 + 2,
        "promiseable": closing_free,
        "accept": False,
    }
    assert CASES["bay"].expected["accept"] and not CASES["hill"].expected["accept"]
    assert not any(ref.partition(":")[2] in SKILL for ref in FILES)


def test_same_reader_different_guidance(tmp_path):
    fixture(tmp_path / "seed")
    for arm in ARMS:
        group = ("sol", "delta", arm)
        trial(tmp_path, False, group)
        row = score(tmp_path, group, [])
        assert row["strict"]
        assert row["read"] == (arm in "CD")
    folder = tmp_path / "read/sol/delta/D/1"
    path = folder / "result.json"
    result = load(path)
    answer = json.loads(result["answer"])
    answer["sources"].pop()
    result["answer"] = json.dumps(answer)
    save(path, result)
    row = score(tmp_path, group, [])
    assert row["correct"] and not row["strict"]
    answer["physical"] = 9
    result["answer"] = json.dumps(answer)
    save(path, result)
    row = score(tmp_path, group, [])
    assert not row["physical"] and row["promiseable"] and row["decision"]


def test_shared_ceiling(tmp_path):
    save(tmp_path / "ledger.json", [{"usd": TARGET - 0.5}])
    one = Meter(tmp_path, "sol", "read")
    one.reserve(100)
    two = Meter(tmp_path, "deepseek", "other")
    with pytest.raises(RuntimeError, match="spending guard"):
        two.reserve(100)
    assert two.stopped
    one._settle_charge(0.01, {})
    third = Meter(tmp_path, "deepseek", "feedback")
    third.reserve(100)
    assert sum(row["usd"] for row in load(tmp_path / "ledger.json")) <= TARGET


def test_second_block_is_separate():
    files, cases = scene(2)
    assert "dispatch desk only" in files["birch:teams/rules.md"]
    assert "dispatch desk" not in FILES["birch:teams/rules.md"]
    assert "projector,5" in files["cedar:counters/delta/export.csv"]
    assert "Q4,paid option,3" in files["quay:orders/delta.csv"]
    assert cases["delta"].expected == {
        "physical": 17,
        "promiseable": 10,
        "accept": True,
    }
    for key, case in cases.items():
        assert case.prompt == CASES[key].prompt
    assert not CASES["delta"].expected["accept"]


def test_secondary_format_check():
    message = 'Explanation\n```json\n{"promiseable": 9}\n```\nAfterword.'
    assert extract(message) == ({"promiseable": 9}, True)
    assert extract(message + message) == ({}, False)
