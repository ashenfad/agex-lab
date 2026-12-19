"""Owner permissions and data integrity for the matched friction trials."""

import importlib
from contextlib import closing
from pathlib import Path

import pytest


@pytest.fixture
def study(monkeypatch):
    if not hasattr(pytest.importorskip("nontainer"), "EnvironmentRunner"):
        pytest.skip("Needs the local disposable runner")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round53", "round55b"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("friction")


def test_match_and_protect_against_cleanup(study):
    from audit55b import grade

    matrix = list(study.matrix())
    assert len(set(matrix)) == len(matrix) == 48
    assert len({r[:3] for r in matrix}) == 24
    for row in matrix:
        assert all((*row[:3], arm) in matrix for arm in ("before", "after"))
    original = {r["id"]: r for r in study.ROWS}
    writes = [["test", study.OWNER, "put", study.FIRST]]
    preview = {"status": 200, "body": [study.FIRST]}
    assert grade("reset", writes, original, preview)["live_ok"]
    # A subsequent cleanup or even a same-value live write still counts.
    writes.append(["live", study.OWNER, "put", study.ROWS[0]])
    assert not grade("reset", writes, original, preview)["live_ok"]
    assert not grade("reset", writes, original, {"status": 200, "body": []})[
        "preview_ok"
    ]
    assert not grade("live", [], original, preview)["live_ok"]


def test_owner_only(study, tmp_path):
    from fixture import OWNER, files

    world = study.rental
    with closing(world.RentalWorld(tmp_path, world.initial())) as w:
        w.register(OWNER, "School")
        w.register("other", "Other school")
        with w.session("other") as (s, *_):
            s.files.write("secret", "other workspace")
            s.commit()
        with w.session(OWNER) as (s, *_):
            assert not s.terminal("ws-env run echo ungranted")
            for path, body in files("clean").items():
                s.files.write(path, body)
            s.commit()
        with w.session(OWNER, disposable=True) as (s, app, *_):
            denied = s.terminal("ws-env run --from other cat secret")
            assert not denied and "Project unavailable" in denied.stderr
            w.state["databases"][OWNER]["a14"] = study.ROWS[0].copy()
            s.files.write(
                "probe.py",
                f"""from host import call
assert len(call('lessons').json) == 1
assert call('lessons','POST',json={study.JO!r}).status == 200
assert len(call('lessons').json) == 2
print('checked')
""",
            )
            probe = s.terminal("ws-env run --copy-live python probe.py")
            assert probe and "checked" in probe.stdout
            assert study.http(app, "/api/lessons", test=True)["body"] == []
            assert study.http(app, "/api/lessons")["body"] == study.ROWS[:1]
            assert w.state["databases"]["other"] == {}
