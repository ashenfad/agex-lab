import pytest

from agex_lab.cedar import ARMS, MARKER, answer, check, fixture, grade, inputs
from agex_lab.discovery import revision
from agex_lab.evolution import access, sources, waves
from agex_lab.evolution_report import provenance


def test_arms_do_not_mix_or_see_the_future():
    seen = set()
    for wave in waves():
        for model, stage, arm in wave:
            for prior, condition in sources(stage, arm).values():
                assert condition in ("seed", arm)
                assert (model, prior, condition) in seen
        seen.update(wave)
    assert len(seen) == 42
    for arm in ARMS:
        assert sources("latest", arm) == sources("explicit", arm)
        assert sources("latest", arm)["current"] == ("trip", arm)
        if arm == "isolated":
            assert not sources("trip", arm)
            assert set(sources("latest", arm)) == {"current"}
        else:
            assert sources("latest", arm)["calendar"] == ("change", "seed")
            assert sources("trip", arm)["calendar"] == ("calendar", "seed")
    assert "directory" not in sources("latest", "open")
    assert "directory" in sources("latest", "brief")


def test_boundaries_and_non_vacuous_policy_change():
    data = {
        "starts": [125, 120, 105, 90, 85, 80, 75, 70],
        "length": 5,
        "events": [[100, 110, "confirmed"]],
    }
    assert answer(data, "trip") == [70, 75, 80, 85, 120, 125]
    assert answer(data, "latest") == [70, 75, 125]
    data["events"] = [[80, 85, "hold"], [70, 100, "cancelled"]]
    assert answer(data, "latest") == [70, 75, 90, 105, 120, 125]
    data["legs"] = [[135, 170, "air"], [55, 65, "rail"]]
    assert answer(data, "latest") == [70, 75]
    assert answer(data, "itinerary") == [[45, 70], [90, 190]]
    for i in range(3):
        data = fixture("latest", i)
        assert data == fixture("explicit", i)
        assert answer(data, "latest") != answer(data, "trip")


def test_replay_requires_fresh_answer_and_checks_input():
    import json

    value = json.dumps(answer(fixture("calendar"), "calendar")).encode()
    tree = inputs("calendar") | {"app.py": b"pass", "answer.json": value}
    result = grade(tree, "calendar")
    assert result["shown"] and not result["passed"] and not any(result["hidden"])
    assert not check(b"true", 1)
    assert not check(b"", None)
    assert MARKER.encode() in tree["input.json"]


def test_dependency_provenance_separates_stale_from_dirty():
    data = {"a.py": b"n=1"}
    lock = (
        f'[libraries.kit]\nsource="directory:shared/kit"\nrevision="{revision(data)}"\n'
    )
    tree = {"ws-libs.toml": lock.encode(), "vendor/kit/a.py": data["a.py"]}
    history = {"directory": ({"shared/kit/a.py": b"n=2"}, None)}
    row = provenance(tree, history)["kit"]
    assert row["clean"] and not row["current"]
    tree["vendor/kit/a.py"] = b"n=2"
    assert not provenance(tree, history)["kit"]["clean"]


def test_real_capture_hides_self():
    pytest.importorskip("nontainer.commons")
    tree = {"shared/kit/ABOUT.md": b"Kit"}
    view = access({"current": (tree, None), "calendar": (tree, None)})
    assert view.mounts["/commons"].fs.list("/") == ["kit"]


def test_change_notices_exclude_rules_and_own_files():
    from agex_lab.changes import notice
    from agex_lab.continuity import links

    old = {
        "calendar": ({"app.py": b"old", "fixed.py": b"unchanged"}, "trace"),
        "current": ({}, None),
    }
    new = {
        "calendar": ({"app.py": b"new policy", "fixed.py": b"unchanged"}, "trace"),
        "current": ({"mine": b"value"}, None),
    }
    assert notice(old, new, "paths").splitlines()[-1] == "calendar:app.py"
    assert (
        notice(old, new, "commands").splitlines()[-1] == "ws-git show calendar:app.py"
    )
    assert "new policy" not in notice(old, new, "paths")
    before = {"calendar": ("old", old["calendar"][0])}
    after = {"calendar": ("ab1234567890aaaa", new["calendar"][0])}
    assert links(before, after, "silent") == []
    assert links(before, after, "qualified") == [
        ("ws-git show calendar@ab1234567890:app.py", b"new policy")
    ]


def test_cross_session_references_survive_a_store_copy(tmp_path):
    import shutil

    from nontainer.wsgit import register_wsgit

    from agex_lab.benchmark import ROOT
    from agex_lab.continuity import open_store, snapshot

    with open_store(tmp_path / "source") as store:
        with store.open("calendar", root=ROOT) as ws:
            ws.files.write("app.py", "first")
        commit = snapshot(store, ["calendar"])["calendar"][0]
        with store.open("calendar", root=ROOT) as ws:
            ws.files.write("app.py", "revised")
    shutil.copytree(tmp_path / "source", tmp_path / "copy")
    with open_store(tmp_path / "copy") as store, store.open("current", root=ROOT) as ws:
        register_wsgit(ws)
        assert (
            ws.terminal(f"ws-git show calendar@{commit[:12]}:app.py").stdout.strip()
            == "first"
        )
        assert ws.terminal("ws-git show calendar:app.py").stdout.strip() == "revised"


def test_null_answer_can_leave_the_old_program_intact():
    import json

    from agex_lab.evolution_report import preservation

    old = json.dumps(answer(fixture("trip", 1), "trip"))
    original = {"app.py": f"open('answer.json','w').write({old!r})".encode()}
    tree = original | {"answer.json": b"null"}
    assert preservation(tree, original) == {
        "app_changed": False,
        "old_trip_works": True,
    }
    tree["app.py"] = b"open('answer.json','w').write('null')"
    assert preservation(tree, original) == {
        "app_changed": True,
        "old_trip_works": False,
    }
