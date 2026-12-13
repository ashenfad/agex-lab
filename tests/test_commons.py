import json
from types import SimpleNamespace

import pytest
from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import ModelStep, ToolCall

from agex_lab import commons, commons_review, commons_tip
from agex_lab.commons import (
    ARMS,
    TARGET,
    StudyMeter,
    execute,
    grade,
    jobs,
    marker,
    produce,
)
from agex_lab.commons_report import records
from agex_lab.commons_view import (
    Commons,
    contributions,
    controlled,
    prepare,
    projection,
    snapshot,
)
from agex_lab.pilot import load, restore_files
from agex_lab.runner import save, solve
from agex_lab.scenarios import CASES, catalog


def script(cmd, answer="[]"):
    return ScriptedProvider(
        [
            ModelStep(tool_calls=(ToolCall(name="terminal", args={"command": cmd}),)),
            ModelStep(text=answer),
        ]
    )


def test_plan_and_producer_separation():
    assert [len(set(jobs(s))) for s in commons.STAGES] == [8, 144, 24]
    producer, expected = produce("game")
    assert "platformer_sprite_helpers" not in producer["prompt"]
    tree = {
        "answer.json": json.dumps(expected).encode(),
        "shared/first/ABOUT.md": b"game",
        "shared/first/example.py": marker("game").encode(),
        "shared/empty/ABOUT.md": b" ",
        "shared/sub/about/ABOUT.md": b"wrong depth",
    }
    result = grade("produce", "game", expected, None, tree)
    assert result["passed"] and result["leak"]
    assert result["listings"] == ["shared/first/ABOUT.md"]
    assert [name for name, _ in contributions(tree)] == ["first"]


def test_eligibility_aliases_and_provenance():
    own = {"shared/a/ABOUT.md": b"self", "private": b"no"}
    workspaces = {
        "user": own,
        "user.delegate": own,
        "v": {
            "shared/a/ABOUT.md": b"first",
            "shared/a/.source.json": b"forged",
            "shared/a-1/ABOUT.md": b"other",
            "shared/a/demo/file": b"example",
            "shared/untitled/data": b"unlisted",
            "notes": b"private",
        },
    }
    view = Commons(projection(workspaces, ["v", "user"], "user"), [])
    assert set(view.sources) == {"a-1", "a-2"}
    assert json.loads(view.read("/a-2/.source.json")) == {
        "session": "v",
        "path": "shared/a",
    }
    assert view.read("/a-2/demo/file") == b"example"
    assert view.read_many(["/a-2/ABOUT.md", "/notes"]) == {"/a-2/ABOUT.md": b"first"}
    assert [a for a, _, _ in projection(workspaces, ["user", "v"], "other")] == [
        "a",
        "a-2",
        "a-1",
    ]
    with pytest.raises(ValueError):
        list(contributions({"shared/../ABOUT.md": b"unsafe"}))


@pytest.mark.parametrize("size", [8, 40, 200])
def test_matched_catalogs(size):
    for case in CASES:
        projects, trees, expected = controlled(case, size)
        original, answers = catalog(case, size)
        assert expected == answers
        assert len(list(projection(trees, projects, "current"))) == size
        for sid, p in projects.items():
            assert trees[sid][p.entry] == original[sid].body.encode()
            about = trees[sid][p.entry.rsplit("/", 1)[0] + "/ABOUT.md"].decode()
            assert about.splitlines() == [p.summary, p.keywords, p.entry, p.usage]


@pytest.mark.parametrize("arm", ARMS)
def test_tools_and_read_only_snapshot(tmp_path, arm):
    kw, expected = prepare(tmp_path, "find", ("luna", "game", arm, "8"))
    cmd = (
        "ws-sessions search hitbox; grep -il hitbox /commons/*/ABOUT.md; "
        "echo changed > /commons/new; find . -name ABOUT.md"
    )
    _, trace, out = solve(script(cmd, json.dumps(expected)), **kw)
    text = trace["messages"][2]["parts"][0]["content"]
    assert ("Read-only" in text) == (arm != "search")
    assert ("command not found" in text) == (arm not in ("search", "both"))
    assert not any("commons" in p for p in out)
    assert len([e for e in kw["directory"].events if e["command"] == "read"]) == (
        0 if arm == "search" else 8
    )
    assert grade("find", "game", expected, trace, out)["passed"]


def test_handoff_only_gets_shared_files(tmp_path, monkeypatch):
    def fake(meter):
        cmd = "echo 14 > answer.json"
        if meter.label.startswith("review/"):
            cmd = "mkdir -p shared/demo; echo readme > shared/demo/ABOUT.md"
        client = SimpleNamespace(timeout=SimpleNamespace(connect=5))
        return SimpleNamespace(
            model=SimpleNamespace(provider=SimpleNamespace(client=client)),
            stream=script(cmd).stream,
        )

    monkeypatch.setattr(commons, "Live", fake)
    monkeypatch.setattr(commons_review, "Live", fake)
    save(tmp_path / "manifest.json", {"study": "commons", "protocol": {}})
    for j in jobs("produce"):
        execute(tmp_path, "produce", j)
    save(tmp_path / "producers.json", snapshot(tmp_path))
    j = ("haiku", "calendar", "commons", "luna")
    with pytest.raises(ValueError, match="Empty commons"):
        prepare(tmp_path, "reuse", j)
    for parent in jobs("produce"):
        commons_review.followup(tmp_path, parent)
    save(tmp_path / "reviewed.json", snapshot(tmp_path / "review"))
    kw, _ = prepare(tmp_path, "reuse", j)
    assert not kw.get("history")
    view = kw["mounts"]["/commons"].fs
    assert view.read("/demo/ABOUT.md") == b"readme\n"
    assert not view.read_many(["/personal.txt", "/demo/personal.txt"])
    assert len(view.sources) == 4
    assert (
        prepare(tmp_path, "reuse", ("haiku", "calendar", "isolated", "luna"))[0][
            "prompt"
        ]
        == kw["prompt"]
    )
    execute(tmp_path, "reuse", j)
    assert j in list(commons_tip.eligible(tmp_path))
    _, _, match = commons_tip.inputs(tmp_path, j)
    assert commons_tip.TIP in match["primer"]
    assert match["prompt"] == kw["prompt"]
    key = tmp_path / "review/produce/luna/calendar"
    assert "personal.txt" in restore_files(key)[0]
    (key / "tree.tar").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        prepare(tmp_path, "reuse", j)


def test_ledger_stop_and_saved_grade_check(tmp_path):
    save(tmp_path / "ledger.json", [{"usd": TARGET, "reserved": False}])
    with pytest.raises(RuntimeError, match="spending"):
        StudyMeter(tmp_path, 4.8, "luna", "test").reserve(100)
    save(
        tmp_path / "manifest.json",
        {"study": "commons", "protocol": {"commons": "wrong"}},
    )
    with pytest.raises(ValueError, match="protocol"):
        list(records(tmp_path))
    assert len(load(tmp_path / "ledger.json")) == 1
