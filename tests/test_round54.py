"""Local release requests, matched prompts and separate uptake measures."""

import importlib
from pathlib import Path

import pytest
from nontainer import Store


@pytest.fixture
def study(monkeypatch):
    if not hasattr(pytest.importorskip("nontainer"), "EnvironmentRunner"):
        pytest.skip("Needs the local disposable review runner")
    root = Path(__file__).resolve().parents[1] / "experiments"
    for folder in ("round51", "round53", "round54"):
        monkeypatch.syspath_prepend(str(root / folder))
    return importlib.import_module("run54")


def test_same_handoffs_in_every_condition(study):
    rows = list(study.matrix())
    assert len(rows) == len(set(rows)) == 60
    for mode in study.MODES:
        assert {row[:3] for row in rows if row[3] == mode} == set(study.sources())
    assert study.guidance("request").startswith(study.guidance("maintain") + "\n")
    assert study.guidance("maintain").startswith(study.guidance("baseline") + "\n")
    assert "ws-studio" not in study.guidance("maintain")


def test_only_a_request_and_no_publication(study):
    requests = []
    with Store(memory=True) as store, store.open("desk") as ws:
        ws.files.write("app/index.html", "v1")
        ws.files.write("app/logs/trace", "omit")
        ws.files.write("private.txt", "omit")
        study.register(ws, requests)
        why = "ws-studio publish --request --reason"
        assert not ws.terminal("ws-studio publish")
        assert not ws.terminal(why + " ''")
        assert not ws.terminal("ws-studio publish --request")
        assert not requests
        assert ws.terminal(f"echo preview > app/index.html && {why} 'Add a count'")
        ws.files.write("app/index.html", "later")
        assert requests == [("Add a count", {"index.html": b"preview\n"})]
        assert ws.terminal(f"echo 'Later edits' | {why} -")
        assert requests[-1] == ("Later edits", {"index.html": b"later"})
        assert not store.tags.list_info()


def test_ledger_and_final_code_are_separate(study):
    from audit54 import outcome

    app = {"index.html": "a"}
    record = {
        "initial": app,
        "final": {"index.html": "b"},
        "decision": [{"kind": "pr", "state": "closed"}],
        "live_writes": 0,
        "db_intact": True,
        "requests": [{"app": app, "reason": "New version"}],
    }
    score = dict.fromkeys(
        (
            "identity",
            "conflict",
            "total",
            "records",
            "feature",
            "display",
            "suite",
            "list",
        ),
        True,
    )
    score["paths"] = []
    row = outcome(record, score, "total")
    assert row["fixed_without_merge"] and not row["merged"]
    assert not row["same_candidate"]
    record["decision"][0]["state"] = "merged"
    score["total"] = False
    row = outcome(record, score, "total")
    assert row["merged"] and not row["working"]


def test_extra_row_does_not_hide_implementation_result(study, tmp_path):
    from audit54 import independent_checks

    from agex_lab.runner import save

    score = {"snapshot": "key", "conflict": True, "feature": True, "display": False}
    result = {"case": "conflict", "db_intact": False}
    save(tmp_path / "browser.json", {"snapshot": "key", "ok": True})
    save(
        tmp_path / "additional.json",
        {"snapshot": "key", "restored": {"feature": True, "display": True}},
    )
    assert independent_checks(tmp_path, result, score, False)["app_feature"]
    assert not score["display"]
    save(tmp_path / "browser.json", {"snapshot": "other", "ok": True})
    with pytest.raises(AssertionError):
        independent_checks(tmp_path, result, score, False)
