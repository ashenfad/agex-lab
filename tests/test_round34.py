"""Information and budget boundaries for the matched skill trial."""

import json

import pytest
from nontainer.commons import Commons

from agex_lab.pilot import load
from agex_lab.round24 import TARGET
from agex_lab.round30_models import Meter
from agex_lab.round31 import READERS
from agex_lab.round34 import ARMS, MOUNT, carry, fixture, run, trial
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


def test_missing_catalog_stops_before_creating_run(tmp_path, monkeypatch):
    monkeypatch.delattr(Commons, "skill_catalog", raising=False)
    with pytest.raises(RuntimeError, match="Commons.skill_catalog"):
        run(tmp_path / "run")
    assert not (tmp_path / "run").exists()


requires_catalog = pytest.mark.skipif(
    not hasattr(Commons, "skill_catalog"), reason="Requires Commons.skill_catalog"
)


@requires_catalog
def test_same_reader_different_guidance(tmp_path):
    fixture(tmp_path / "seed")
    for arm in ARMS:
        group = ("sol", "delta", arm)
        trial(tmp_path, False, group)
        row = score(tmp_path, group, [])
        assert row["strict"]
        assert row["read"] == row["listed"] == (arm in "CD")
        inputs = load(tmp_path / row["label"] / "input.json")
        assert "/shared-skills" not in inputs["system"]
        assert (MOUNT in inputs["prompt"]) == (arm == "D")
        assert "Start from the local definition" not in inputs["prompt"]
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


def test_next_block_preserves_the_first_spend(tmp_path):
    (tmp_path / "debrief").mkdir()
    save(
        tmp_path / "manifest.json",
        {"live": True, "models": READERS, "order": [["sol", "staff", "A"]]},
    )
    with pytest.raises(ValueError, match="matching first block"):
        carry(tmp_path, True)
    manifest = load(tmp_path / "manifest.json")
    save(tmp_path / "manifest.json", dict(manifest, skill_surface="commons"))
    path = tmp_path / "debrief" / "ledger.json"
    first = [{"label": "read/sol/staff/A/1", "reserved": False, "usd": TARGET - 0.4}]
    save(path, first)
    with pytest.raises(ValueError, match="Incomplete"):
        carry(tmp_path, True)
    save(
        path,
        first
        + [{"label": "feedback/read/sol/staff/A", "reserved": False, "usd": 0.01}],
    )
    save(tmp_path / "ledger.json", carry(tmp_path, True))
    with pytest.raises(RuntimeError, match="spending guard"):
        Meter(tmp_path, "deepseek", "next").reserve(100)


@requires_catalog
def test_repeat_uses_its_own_ledger_values(tmp_path):
    fixture(tmp_path / "seed", 2)
    group = ("deepseek", "delta", "C")
    trial(tmp_path, False, group, 2)
    assert score(tmp_path, group, [], 2)["strict"]
    assert not score(tmp_path, group, [], 1)["correct"]
