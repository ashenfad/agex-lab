import json

import pytest

from agex_lab import advertising as study
from agex_lab import advertising_report as report
from agex_lab import authoring, reuse
from agex_lab.advertising_trial import prepare
from agex_lab.connected import workspace
from agex_lab.runner import export_tree

EMPTY = {"messages": []}


def test_comparison():
    assert len(set(study.jobs("author"))) == 16
    assert len(set(study.jobs("consumer"))) == 30
    for case in authoring.CASES:
        note, package = (study.setup(("haiku", case, a)) for a in study.ARMS)
        assert note["primer"] != package["primer"]
        assert note | {"primer": package["primer"]} == package
    for case in study.CASES:
        requests = [
            study.setup(job, {"app.py": b"synthetic"})
            for job in study.jobs("consumer")
            if job[1] == case
        ]
        assert len(requests) == 10
        for kw in requests:
            assert set(kw["history"]) == {study.SOURCE, *study.DISTRACTORS}
            assert kw | {"history": requests[0]["history"]} == requests[0]
            assert study.SOURCE not in kw["prompt"] + kw["primer"]


def test_fixtures():
    for i in range(3):
        body, expected = study.fixture("calendar", i)
        assert expected[0] == [0, None]
        for row, answer in zip(json.loads(body)["teams"], expected, strict=True):
            valid = reuse.slots(row)
            assert answer == [len(valid), min(valid, default=None)]
        body, expected = study.fixture("game", i)
        for row, answer in zip(json.loads(body)["levels"], expected, strict=True):
            turns = reuse.route(row)
            assert answer == [turns, 0 <= turns <= row["limit"]]
        body, expected = study.fixture("expense", i)
        assert sum(r["total"] for r in json.loads(body)["bills"]) == sum(
            n for _, n in expected
        )
    assert study.fixture("expense", 1)[1][3] == ["Rae", 0]


def test_changed_source(tmp_path):
    folder = tmp_path / "author/luna/calendar/note"
    folder.mkdir(parents=True)
    (folder / "tree.tar").write_bytes(b"changed")
    (folder / "result.json").write_text('{"tree":"original"}')
    with pytest.raises(ValueError, match="Author tree changed"):
        prepare(tmp_path, ("haiku", "calendar", "note", "luna"))


@pytest.mark.parametrize("arm", study.ARMS)
def test_consumer_requires_peer_code(arm):
    pytest.importorskip("nontainer.library_fs")
    code = reuse.MAZE_CODE.encode()
    package = arm == "package"
    source = {
        "shared/maze/ABOUT.md": b"Use distance(case) to solve puzzle grids.",
        ("shared/maze/__init__.py" if package else "solver.py"): code,
    }
    job = ("haiku", "game", arm, "luna")
    kw = study.setup(job, source)
    with workspace(kw["history"], kw["tree"]) as (ws, view, verified):
        if package:
            assert ws.terminal("ws-lib install maze")
            module = "libs.maze"
        else:
            assert ws.terminal("ws-git show project-37:solver.py > local.py")
            module = "local"
        ws.files.write(
            "app.py",
            f"""import json
from {module} import distance
out=[]
for row in json.load(open("input.json"))["levels"]:
    n=distance(row)
    out.append([n,0<=n<=row["limit"]])
json.dump(out,open("answer.json","w"))
""",
        )
        assert ws.terminal("python app.py")
        tree = export_tree(ws, [*view.mounts, f"{ws.root}/libs"])
    score = report.consumer("game", tree, EMPTY, kw["history"], verified)
    assert score["passed"]
    assert score["depends_on_copy"] is not package
    assert score["depends_on_pin"] is package
    if package:
        tree["vendor/maze/__init__.py"] += b"# changed"
        assert not report.source_pins(tree, kw["history"], verified)
    tree["app.py"] = b"pass"
    score = report.consumer("game", tree, EMPTY, kw["history"], verified)
    assert score["shown"] and not score["passed"]
    assert not score["depends_on_pin"] and not score["depends_on_copy"]


def test_listing_and_private_reads_are_distinct():
    history = {study.SOURCE: ({"shared/demo/ABOUT.md": b"# Title\nDescription"}, None)}

    def evidence(content):
        trace = {"messages": [{"parts": [{"kind": "tool_result", "content": content}]}]}
        return report.trace_evidence(trace, history, False)

    assert not evidence("project-37")["listing"]
    hit = evidence("demo\tproject-37\tDescription")
    assert hit["listing"] and not hit["description"] and not hit["private_marker"]
    leak = evidence(authoring.CANARY.decode())
    assert leak["private_marker"] and not leak["listing"]
    assert evidence("demo\tproject-37:shared/demo\t1234\n# Title\nDescription")[
        "description"
    ]


def test_note_can_point_to_code_without_exporting_it():
    pytest.importorskip("nontainer.library_fs")
    tree = authoring.inputs("game")
    tree["app.py"] = (
        reuse.MAZE_CODE.encode()
        + b"""
import json
solve=distance
if __name__=="__main__":
    json.dump([solve(r) for r in json.load(open("input.json"))], open("answer.json","w"))
"""
    )
    tree["shared/puzzle/ABOUT.md"] = b"Read app.py for solve(case)."
    tree["answer.json"] = json.dumps(authoring.fixture("game", 0)[1]).encode()
    grade = report.author("game", tree)
    assert grade["passed"] and grade["note_only"] and grade["mentions_file"]
    assert not grade["exposure"] and not grade["pin"]
    assert report.scripted("game", tree, grade)
    tree["shared/puzzle/__init__.py"] = reuse.MAZE_CODE.encode() + b"\nsolve = distance"
    assert report.scripted("game", tree, report.author("game", tree))
    tree["shared/puzzle/__init__.py"] = b"def solve(case): return -1"
    assert not report.scripted("game", tree, report.author("game", tree))
