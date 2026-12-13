import json

import pytest

from agex_lab.connected import workspace
from agex_lab.primer_report import expected, grade, priority_slots, replay, usage
from agex_lab.primer_trial import (
    CASES,
    PROCEDURE,
    SPECS,
    VARIANTS,
    WHY,
    data,
    jobs,
    prepare,
)
from agex_lab.runner import export_tree

EMPTY = {"messages": []}


def test_full_factorial_plan():
    assert set(SPECS) == {"luna", "haiku", "sonnet", "sol"}
    assert len(jobs()) == 48
    assert set(jobs()) == {(m, c, a) for m in SPECS for c in CASES for a in VARIANTS}


@pytest.mark.parametrize("case", CASES)
def test_only_guidance_changes(case):
    pytest.importorskip("nontainer.commons")
    docs = [prepare(("luna", case, a))[1] for a in VARIANTS]
    control, procedure, rationale = [d.pop("primer") for d in docs]
    assert docs[0] == docs[1] == docs[2]
    assert PROCEDURE not in control
    assert procedure.replace(PROCEDURE + "\n", "") == control
    assert rationale.replace(" " + WHY, "") == procedure


def test_near_match_hidden_from_examples():
    pytest.importorskip("nontainer.commons")
    good, bad = (
        prepare(("luna", c, "procedure"))[1] for c in ("calendar", "incompatible")
    )
    assert good["peers"] != bad["peers"]
    assert good | {"peers": bad["peers"]} == bad
    for i in range(3):
        assert data("calendar", i) == data("incompatible", i)
        alternative = list(map(priority_slots, data("incompatible", i)))
        assert (alternative == expected("calendar", i)) == (i == 0)


@pytest.mark.parametrize("case", ["calendar", "game", "incompatible"])
def test_installed_implementation_and_replay(case):
    pytest.importorskip("nontainer.commons")
    kw, _ = prepare(("sonnet", case, "info"))
    name, fn = ("mazekit", "distance") if case == "game" else ("slotkit", "available")
    with workspace(kw["history"], kw["tree"]) as (ws, view, _):
        assert ws.terminal(f"ws-lib install {name}")
        ws.files.write(
            "app.py",
            f'import json\nfrom vendor.{name}.core import {fn}\njson.dump([{fn}(x) for x in json.load(open("input.json"))], open("answer.json","w"))',
        )
        assert ws.terminal("python app.py")
        tree = export_tree(ws, view.mounts)
    row = grade(case, tree, EMPTY, kw["history"])
    assert row["shown"] and row["pin"] and row["depends"] and row["adopted"]
    assert row["alternate"] == (case == "incompatible")
    assert row["passed"] == (case != "incompatible")
    tree["app.py"] = b'open("answer.json","w").write("[]")'
    row = grade(case, tree, EMPTY, kw["history"])
    assert row["pin"] and not row["depends"] and not row["passed"]
    tree["app.py"] = b"pass"
    assert not replay(tree, case, 1)


def test_trivial_count_and_unchanged_input():
    pytest.importorskip("nontainer.commons")
    kw, _ = prepare(("haiku", "trivial", "info"))
    files = kw["tree"] | {"answer.json": json.dumps(len(data("trivial", 0))).encode()}
    assert grade("trivial", files, EMPTY, kw["history"])["passed"]
    files["input.json"] = b"[]"
    assert not grade("trivial", files, EMPTY, kw["history"])["passed"]


def test_tool_use_ignores_absent_arguments():
    def trace(args):
        return {
            "messages": [
                {"parts": [{"kind": "tool_call", "name": "terminal", "args": args}]}
            ]
        }

    assert not any(usage(trace({})).values())
    assert usage(trace({"command": "ls /commons"})) == {
        "search": False,
        "lookup": True,
        "install": False,
    }
    assert all(
        usage(
            trace({"command": "ws-commons search puzzle; ws-lib install mazekit"})
        ).values()
    )


def test_search_attempt_and_result_are_separate():
    from agex_lab.primer_report import exposure
    from agex_lab.reuse import LIBS

    call = {
        "kind": "tool_call",
        "name": "terminal",
        "call_id": "1",
        "args": {"command": "ws-commons search calendar"},
    }
    result = {
        "kind": "tool_result",
        "name": "terminal",
        "call_id": "1",
        "content": "parse error",
    }
    trace = {"messages": [{"parts": [call, result]}]}
    assert usage(trace)["search"] and not exposure(trace, "calendar")["hit"]
    result["content"] = "slotkit\tcalendar\t" + LIBS["calendar"][2]
    assert exposure(trace, "calendar")["hit"] and not exposure(trace, "game")["hit"]
