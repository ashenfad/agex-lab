"""Information and budget boundaries for the matched skill trial."""

import json

import pytest

from agex_lab.pilot import load
from agex_lab.round24 import TARGET
from agex_lab.round30_models import Meter
from agex_lab.round34 import ARMS, fixture, trial
from agex_lab.round34_audit import score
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
