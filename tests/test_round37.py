"""Round 37 controls. Verify exposure and grade a stale answer independently."""

import json
from itertools import product

import pytest

from agex_lab.pilot import load
from agex_lab.round35 import label_for
from agex_lab.round36 import trial
from agex_lab.round36_audit import score
from agex_lab.round36_review import paired, references
from agex_lab.round36_world import GENERIC, STATES, cases, prepare, reminder
from agex_lab.round37 import STUDY, design
from agex_lab.runner import save


def test_full_matched_design():
    order = design()
    assert len(order) == len(set(order)) == 96
    for i in range(0, len(order), 6):
        group = order[i : i + 6]
        assert len({g[1:4] for g in group}) == 1
        assert {(g[0], g[4]) for g in group} == set(product(STATES, STUDY.arms))
    assert len(STUDY.extra_turns) == 20
    assert len({q for q, _ in STUDY.extra_turns}) == 20


def test_cutoff_and_supplier_boundaries():
    for block in (1, 2):
        for state in STATES:
            expected = cases(state, block)
            for task, case in cases(state, block, STUDY).items():
                assert case.expected["physical"] == expected[task].expected["physical"]
                assert (
                    case.expected["promiseable"]
                    == expected[task].expected["promiseable"]
                )
                ask = STUDY.ask(block, task)
                assert f"pickup of {ask} " in case.prompt
                assert case.expected["accept"] == (case.expected["promiseable"] >= ask)
    assert cases("current", 1, STUDY)["port"].expected["accept"]
    assert cases("stale", 1, STUDY)["port"].expected == {
        "physical": 16,
        "promiseable": 9,
        "accept": False,
    }


def test_actual_histories_and_reminders(tmp_path):
    try:
        sources = {str(i): prepare(tmp_path, i, STUDY) for i in (1, 2)}
    except ValueError as exc:
        if "recursive listing guidance" in str(exc):
            pytest.skip("Requires updated Nontainer terminal description")
        raise
    save(tmp_path / "manifest.json", {"sources": sources})
    for block, position in ((1, "010-"), (2, "016-")):
        refs = sources[str(block)]
        assert refs["current"]["pin"] == refs["stale"]["pin"]
        for state in STATES:
            assert position in refs[state]["latest"]
    for arm in STUDY.arms:
        group = ("stale", 1, "sol", "port", arm)
        trial(tmp_path, False, group, STUDY)
        row = score(tmp_path, group, [], STUDY)
        assert row["decision"] and row["cutoff_sensitive"] and row["flip"]
        assert row["direct"] == (arm == "cited")
        assert row["latest"] and row["strict"]
        mem = reminder(1, arm, sources["1"]["stale"]["pin"])
        assert (GENERIC in mem) == (arm == "generic")
        assert ("002-" in mem) == (arm == "cited")
    path = tmp_path / label_for(group) / "result.json"
    result = load(path)
    # The user's original bulletin is also available as a trace event.
    event = (
        sources["1"]["stale"]["latest"].removesuffix("run.md") + "events/001-user.md"
    )
    for ref, valid in [(event, True), ("other:" + event.split(":", 1)[1], False)]:
        save(path, {**result, "answer": json.dumps({"sources": [ref]})})
        (checked,) = references(tmp_path, [row], check_events=True)
        assert checked["bulletin_event"] == checked["bulletin_any"] == valid
        assert not checked["bulletin_or_head"]
    for answer, obsolete in [
        ({"physical": 16, "promiseable": 10, "accept": True}, False),
        (cases("current", 1, STUDY)["port"].expected, True),
    ]:
        save(path, {**result, "answer": json.dumps(answer)})
        row = score(tmp_path, group, [], STUDY)
        assert row["obsolete"] == obsolete and row["plus_one"] != obsolete
        assert not row["decision"] and not row["correct"]


def test_comparisons_are_matched_and_arm_specific():
    rows = [
        {
            "model": model,
            "state": "current",
            "block": 1,
            "task": "port",
            "arm": arm,
            "calls": n,
        }
        for model in ("sol", "deepseek")
        for arm, n in zip(STUDY.arms, (7, 4, 5), strict=True)
    ]
    generic, cited = STUDY.arms[1:]
    selected = [r for r in rows if r["arm"] in (generic, cited)]
    assert paired(selected, "calls", (generic, cited)) == {"higher": 2}
    with pytest.raises(ValueError, match="Incomplete"):
        paired(selected[:-1], "calls", (generic, cited))
