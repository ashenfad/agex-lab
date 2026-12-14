import json

import pytest

pytest.importorskip("nontainer.commons")

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from agex_lab.communication import (
    ARMS,
    BUGS,
    CHANGES,
    GUIDES,
    OWNER,
    delivered,
    jobs,
    package,
    world,
)
from agex_lab.communication_grade import preflight
from agex_lab.communication_report import comparable, package_version, preview, verify
from agex_lab.communication_trial import conduct


def test_matrix():
    models = {"luna", "haiku", "sonnet", "sol"}
    assert len(jobs()) == 120
    assert set(jobs()) == {
        (stage, model, case, arm)
        for stage, cases, arms in (("A", CHANGES, ARMS), ("B", BUGS, GUIDES))
        for model in models
        for case in cases
        for arm in arms
    }


def test_maintainer_version_matches_fixture():
    for change, expected in [
        (None, "1.0.0"),
        ("affected", "1.0.1"),
        ("feature", "1.1.0"),
        ("breaking", "2.0.0"),
    ]:
        assert package_version(package("calendar", change), "shared/slots/") == expected


def test_hidden_controls():
    preflight()


@pytest.mark.parametrize("arm", ARMS)
def test_sdk_prompted_opening(arm):
    job = ("A", "luna", "affected", arm)
    with world(job) as (_, ws, *_):
        with ws.turn(inbox=ws.inbox()) as turn:
            note = turn.opening(woken=False) or ""
        assert note.count("event from ws-lib " + OWNER) == int(
            arm in ("passive", "both")
        )
        assert note.count("event from session " + OWNER) == int(
            arm in ("direct", "both")
        )
        assert note.count(CHANGES["affected"]) == (
            0 if arm == "silent" else 2 if arm == "both" else 1
        )
        with ws.turn(inbox=ws.inbox()) as turn:
            assert not turn.opening(woken=False)


@pytest.mark.parametrize("arm", ARMS)
def test_opening_and_archive(tmp_path, arm, prompted_notes):
    if arm != "silent" and not prompted_notes:
        pytest.skip(
            "Prompted turn delivery requires the Round 17 agex checkout (6ceb15b)"
        )
    job = ("A", "luna", "affected", arm)
    result = conduct(job, ScriptedProvider([says("ok")]), tmp_path)
    assert result["status"] == "completed"
    assert not result["notes"]
    result.update(requests=1, usd=0)
    calls = [{"reserved": False, "usd": 0}]
    verify(tmp_path, result, calls)
    with pytest.raises(ValueError, match="Ledger"):
        verify(tmp_path, result, [{"reserved": True, "usd": 0}])
    (tmp_path / "trace.json").write_text("{}")
    with pytest.raises(ValueError, match="Corrupt"):
        verify(tmp_path, result, calls)


def test_different_guidance_and_heads_only():
    def normalize(arm, text="same"):
        return comparable(
            ("B", "luna", "calendar", arm),
            {
                "head": None,
                "primer": text + "\n" + GUIDES[arm],
                "system": text + "\n" + GUIDES[arm],
            },
            {},
        )

    assert normalize("changelog") == normalize("stewardship")
    assert normalize("changelog", "different") != normalize("stewardship")


@pytest.mark.parametrize("arm", GUIDES)
def test_only_changelog_condition_teaches_changelog(arm):
    with world(("B", "sol", "expense", arm)) as (_, _, _, _, spec):
        assert spec["primer"].count("CHANGELOG.md") == int(arm == "changelog")


def test_pins_do_not_reveal_copies_and_messages_do_not_wake():
    with world(("B", "sol", "expense", "info")) as (store, _, _, tools, spec):
        found = tools.terminal("ws-lib consumers shares --json")
        assert {row["session"] for row in json.loads(found.text)} == {
            "project-22",
            "project-09",
            "project-54",
        }
        assert not tools.terminal(
            "ws-sessions send project-09 'Check local tip'"
        ).is_error
        assert delivered(store, spec["peers"]) == {
            "project-09": [{"label": "session " + OWNER, "text": "Check local tip"}]
        }


def test_preview_uses_first_change_message():
    assert not preview("calendar", package("calendar"))
    assert CHANGES["affected"] in preview("calendar", package("calendar", "affected"))
    assert "split(bill)" in preview("expense", package("expense", "clean"))
