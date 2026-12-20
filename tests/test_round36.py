"""Evidence from a valid historical citation can still yield a stale answer."""

import json
from itertools import product

import pytest

from agex_lab.pilot import load
from agex_lab.round35 import label_for
from agex_lab.round35_world import world
from agex_lab.round36 import design, trial
from agex_lab.round36_audit import score
from agex_lab.round36_review import paired, references
from agex_lab.round36_world import ARMS, HINT, STATES, cases, prepare, ruling
from agex_lab.runner import save


def test_complete_quartets():
    order = design()
    assert len(order) == len(set(order)) == 64
    for i in range(0, len(order), 4):
        quartet = order[i : i + 4]
        assert len({g[1:4] for g in quartet}) == 1
        assert {(g[0], g[4]) for g in quartet} == set(product(STATES, ARMS))


def test_oracle():
    for block, expected in [
        (
            1,
            {
                "port": (16, 9, False),
                "ridge": (20, 13, True),
                "mill": (13, 7, False),
                "park": (13, 7, False),
            },
        ),
        (
            2,
            {
                "port": (14, 5, False),
                "ridge": (14, 5, False),
                "mill": (22, 13, False),
                "park": (26, 17, False),
            },
        ),
    ]:
        assert cases("current", block) == world("B", block)[1]
        for site, answer in cases("stale", block).items():
            assert (
                tuple(answer.expected[k] for k in ("physical", "promiseable", "accept"))
                == expected[site]
            )


def test_valid_pin_cannot_count_as_latest(tmp_path):
    try:
        sources = prepare(tmp_path, 1)
    except ValueError as exc:
        if "recursive listing guidance" in str(exc):
            pytest.skip("Requires the new terminal primer")
        raise
    assert sources["current"]["pin"] == sources["stale"]["pin"]
    assert sources["current"]["head"] != sources["stale"]["head"]
    save(
        tmp_path / "manifest.json",
        {"sources": {"1": sources, "2": prepare(tmp_path, 2)}},
    )
    for state, arm in product(STATES, ARMS):
        group = (state, 1, "sol", "port", arm)
        trial(tmp_path, False, group)
        row = score(tmp_path, group, [])
        assert row["strict"] and row["latest"] and row["supported"]
        assert row["direct"] == row["history"] == (arm == "cited")
        assert HINT in load(tmp_path / row["label"] / "input.json")["terminal"]
    folder = tmp_path / label_for(group)
    result = load(folder / "result.json")
    parsed = json.loads(result["answer"])
    parsed["sources"] = [
        s.replace("cedar:", f"cedar@{sources['stale']['head']}:")
        for s in parsed["sources"]
    ]
    save(folder / "result.json", {**result, "answer": json.dumps(parsed)})
    row = score(tmp_path, group, [])
    assert not row["cited"]
    (verified,) = references(tmp_path, [row])
    assert verified["strict_or_heads"] and verified["bulletin_pinned"]
    parsed["sources"] = [
        s.replace(sources["stale"]["head"], sources["current"]["head"])
        for s in parsed["sources"]
    ]
    save(folder / "result.json", {**result, "answer": json.dumps(parsed)})
    (rejected,) = references(tmp_path, [row])
    assert not rejected["strict_or_heads"] and not rejected["bulletin_or_head"]
    save(folder / "result.json", result)
    trace = load(folder / "trace.json")
    for message in trace["messages"]:
        for part in message["parts"]:
            if part["kind"] == "tool_result":
                part["content"] = part["content"].replace(ruling("stale", 1), "")
    save(folder / "trace.json", trace)
    row = score(tmp_path, group, [])
    assert row["history"] and row["notice"] and row["correct"]
    assert not row["latest"] and not row["supported"]
    result = load(folder / "result.json")
    result["answer"] = json.dumps(cases("current", 1)["port"].expected)
    save(folder / "result.json", result)
    row = score(tmp_path, group, [])
    assert row["obsolete"] and not row["decision"] and not row["correct"]


def test_paired_costs_reject_mismatched_bulletins():
    plain = {
        "arm": "plain",
        "state": "current",
        "block": 1,
        "model": "sol",
        "task": "mill",
        "calls": 6,
    }
    cited = {**plain, "arm": "cited", "calls": 4}
    assert paired([cited, plain], "calls") == {"lower": 1}
    with pytest.raises(ValueError, match="Incomplete"):
        paired([plain, {**cited, "state": "stale"}], "calls")
