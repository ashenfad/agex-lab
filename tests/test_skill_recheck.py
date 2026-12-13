"""Ensure that Round 13 can only compare the same jobs and settings."""

import json
from importlib.util import find_spec
from unittest.mock import patch

import pytest

from agex_lab import skill_study
from agex_lab.skill_catalog import relabel
from agex_lab.skill_recheck import ROUTING, matched, read_scores
from agex_lab.skill_trial import capture


def test_studio_can_change_but_not_the_protocol():
    old = {"studio": {"prompts.py": "a"}, "jobs": [["luna", "edit", "current"]]}
    new = old | {"studio": {"prompts.py": "b"}}
    matched(old, new)
    with pytest.raises(ValueError, match="protocol"):
        matched(old, new | {"jobs": [["luna", "once", "current"]]})


def test_pairing_uses_job_identity_and_rejects_duplicates(tmp_path):
    jobs = [("haiku", "app", "both"), ("luna", "app", "both")]
    rows = [
        json.dumps({"model": m, "case": c, "arm": a, "grade": "ok"}) + "\n"
        for m, c, a in reversed(jobs)
    ]
    file = tmp_path / "results.jsonl"
    file.write_text("".join(rows))
    assert read_scores(tmp_path, jobs)[jobs[0]]["model"] == "haiku"
    for bad in (rows[:1], rows + rows, [rows[0], rows[1].replace("haiku", "sol")]):
        file.write_text("".join(bad))
        with pytest.raises(ValueError, match="cells"):
            read_scores(tmp_path, jobs)


@pytest.mark.skipif(
    find_spec("nontainer_studio") is None, reason="Requires the editable Studio stack"
)
def test_product_labels_and_controls(tmp_path):
    from nontainer_studio.prompts import STUDIO_PRIMER

    if skill_study.OLD in STUDIO_PRIMER:
        pytest.skip("Round 12 baseline checkout")
    with patch.object(skill_study, "OLD", ROUTING):
        capture(tmp_path)
    for mode in ("current", "agno-solo", "agno-team", "agex-team"):
        doc = json.loads((tmp_path / f"{mode}.json").read_text())
        assert relabel(doc["system"]) == doc["system"]
        assert ROUTING in doc["system"]
        assert "Skip test_app for headless jobs" in doc["tools"]["terminal"]
    assert skill_study.NEW in json.loads((tmp_path / "both.json").read_text())["system"]
