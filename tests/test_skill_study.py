"""The core lab can check the design without Studio or provider credentials."""

from copy import deepcopy
from importlib.util import find_spec

import pytest

from agex_lab.skill_catalog import LABELS, relabel, trials
from agex_lab.skill_report import evidence, grade, timing
from agex_lab.skill_study import (
    ARMS,
    CASES,
    INPUTS,
    NEW,
    OLD,
    SEED,
    jobs,
    revise,
    shorten,
    studio,
)
from agex_lab.skill_trial import check_arms, snapshot


def test_trials_are_matched():
    assert set(jobs()) == {
        (m, c, a) for m in ("luna", "haiku") for c in CASES for a in ARMS
    }
    assert len(set(jobs(True))) == 8
    for m, c, _ in trials():
        assert (m, c, "current") in jobs()
        assert c in ("reminder", "app")


def test_only_expected_text_can_change():
    text = "---\nname: scheduling\ndescription: do work\n---\nold notes"
    assert shorten(text, "scheduling").split("---")[1] == text.split("---")[1]
    with pytest.raises(ValueError):
        revise("already changed", "primer")
    assert revise(OLD, "both") == NEW
    docs = {
        arm: {
            "system": revise(OLD, arm),
            "tools": {"terminal": "same"},
            "guides": {
                name: "short" if arm in ("skills", "both") else "baseline"
                for name in LABELS
            },
        }
        for arm in ARMS
    }
    check_arms(docs)
    broken = deepcopy(docs)
    broken["skills"]["tools"]["terminal"] = "different"
    with pytest.raises(ValueError, match="system or tools"):
        check_arms(broken)
    docs["primer"]["guides"]["other"] = "new"
    with pytest.raises(ValueError, match="guides"):
        check_arms(docs)


def test_labels_change_exactly_two_lines():
    src = "first\n- scheduling: x\n- unrelated: y\n- building-apps: z\n"
    result = relabel(src)
    assert result.startswith("first\n") and "- unrelated: y\n" in result
    assert all(s in result for s in LABELS.values())
    with pytest.raises(ValueError):
        relabel(src + src)


def test_skill_read_needs_output_and_control_preserves_input():
    parts = [
        {
            "kind": "tool_call",
            "name": "terminal",
            "args": {"command": "cat skills/scheduling/SKILL.md"},
        }
    ]
    trace = {"messages": [{"parts": parts}]}
    assert not evidence(trace)["scheduling"]
    parts.append(
        {
            "kind": "tool_result",
            "content": "---\nname: scheduling\n---",
            "is_error": False,
        }
    )
    assert evidence(trace)["scheduling"]
    files = {"inbox.txt": INPUTS["once"]["inbox.txt"].encode(), "count.txt": b"4\n"}
    assert grade("once", files, {"live_tables": []}) == "ok"
    assert grade("once", files | {"inbox.txt": b""}, {"live_tables": []}) != "ok"
    assert grade("once", files, {"live_tables": [["writes"]]}) != "ok"


@pytest.mark.skipif(
    find_spec("nontainer_studio") is None, reason="Round 12 Studio environment"
)
def test_replay_checks_settings_command_and_guide_mount():
    from unittest.mock import patch

    from nontainer_studio.prompts import STUDIO_PRIMER

    from agex_lab import skill_study
    from agex_lab.skill_recheck import ROUTING

    anchor = ROUTING if ROUTING in STUDIO_PRIMER else OLD
    with patch.object(skill_study, "OLD", anchor), studio(arm="both") as session:
        doc = snapshot(session)
        assert NEW in doc["system"]
        assert "ws-app-cron" in doc["guides"]["building-apps"]
    files = {"cron/scan.cron": SEED.replace("0 7 * * *", "0 9 * * 1-5").encode()}
    assert grade("edit", files, {"live_tables": []}) == "ok"
    changed = {"cron/scan.cron": files["cron/scan.cron"].replace(b"2m", b"5m")}
    assert grade("edit", changed, {"live_tables": []}) == "changed timeout"
    assert (
        grade("edit", {"cron/scan.cron": SEED.encode()}, {"live_tables": []})
        == "inactive or wrong time"
    )


@pytest.mark.parametrize("weekday", [False, True])
@pytest.mark.parametrize(
    ("expression", "zone", "expected"),
    [
        ("0 9 * *", "UTC", True),
        ("0 9 * 1", "UTC", False),
        ("0 10 * *", "Europe/Berlin", False),
        ("0 9,10 * *", "UTC", False),
    ],
)
def test_recurrence_across_months_and_dst(weekday, expression, zone, expected):
    from nontainer.schedule_specs import parse_schedule

    days = "1-5" if weekday else "*"
    body = f"# tz={zone}\n{expression} {days}  echo ok\n"
    spec = parse_schedule("trial", body.encode(), "author")
    # The locked SDK has next_after. It agrees with next_nominal on these
    # unbounded expressions without a start date or cutoff.
    assert timing(spec.next_after, weekday) is expected
