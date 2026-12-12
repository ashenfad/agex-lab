import json
from collections import Counter

import pytest
from agex.providers.scripted import ScriptedProvider
from agex.record import Usage
from nontainer.conformance.corpus import ModelStep, ToolCall

from agex_lab import interfaces
from agex_lab.cli import parser
from agex_lab.directory import Directory, ranked
from agex_lab.interfaces import SharedMeter, Trial, execute, inputs, plan
from agex_lab.pilot import load
from agex_lab.runner import solve
from agex_lab.scenarios import CASES, catalog, grade_native


def scripted(command, reply):
    return ScriptedProvider(
        [
            ModelStep(
                tool_calls=(ToolCall(name="terminal", args={"command": command}),)
            ),
            ModelStep(text=reply),
        ]
    )


def test_plan():
    args = parser().parse_args(
        ["interfaces", "tmp", "--suites", "find", "apply", "transfer"]
    )
    trials = list(plan(args))
    assert len(set(trials)) == 172
    assert Counter(t.suite for t in trials) == {
        "find": 108,
        "apply": 48,
        "transfer": 16,
    }
    assert not any(t.arm == "isolated" and t.suite == "find" for t in trials)
    assert not any(t.case.startswith(("E3", "E4")) for t in trials)


@pytest.mark.parametrize("size", [8, 40, 200])
@pytest.mark.parametrize("case", CASES)
def test_catalog(size, case):
    projects, expected = catalog(case, size)
    assert len(projects) == len({p.summary for p in projects.values()}) == size
    assert len(expected) == len(CASES[case].relevant)
    assert set(expected) <= projects.keys()
    assert catalog(case, size) == (projects, expected)
    if case == "compose":
        assert len(expected) == 2
    if case == "negative":
        assert not expected


def test_terminal():
    projects, history, tree, prompt, expected, _ = inputs(
        Trial("luna", "find", "calendar", 200, "search"), None
    )
    name = expected[0]
    directory = Directory("search", projects)
    command = f"""ws-sessions search calendar lunch scheduling --json | jq -r '.[0].id'
ws-sessions ls --long | grep -i 'team calendar'
ws-sessions info {name}
ws-git show {name}:availability.py"""
    _, trace, _ = solve(
        scripted(command, json.dumps(expected)),
        {"max_tokens": 512, "max_steps": 3},
        prompt,
        tree,
        history=history,
        directory=directory,
    )
    out = trace["messages"][2]["parts"][0]["content"]
    assert out.splitlines()[0] == name
    assert "Team calendar" in out and "def windows" in out
    assert directory.events[0]["results"][0] == name
    assert directory.events[-1]["exit"] == 0
    assert grade_native(CASES["calendar"], expected, True, trace, {})["passed"]
    assert not ranked(directory.rows, "absentword")


@pytest.mark.parametrize("case", CASES)
def test_scripted_native(case, tmp_path, monkeypatch):
    projects, expected = catalog(case, 40)

    def provider(meter):
        if "/find/" in "/" + meter.label:
            return scripted("ws-sessions ls", json.dumps(expected))
        return scripted(
            "echo '" + json.dumps(CASES[case].answer) + "' > answer.json", "done"
        )

    monkeypatch.setattr(interfaces, "Live", provider)
    for suite in ["find", "apply"]:
        trial = Trial("luna", suite, case, 40, "rich")
        execute(trial, tmp_path, 5, None, "docker")
        folder = tmp_path / trial.label
        assert load(folder / "grade.json")["passed"]
        if suite == "apply":
            assert load(folder / "events.json") == []
        else:
            assert load(folder / "events.json")[0]["results"] == list(projects)


def test_shared_budget(tmp_path):
    a = SharedMeter(tmp_path, 1.6, "luna", "a")
    b = SharedMeter(tmp_path, 1.6, "haiku", "b")
    a.reserve(1024)
    b.reserve(1024)
    with pytest.raises(RuntimeError, match="Budget stop"):
        SharedMeter(tmp_path, 1.6, "luna", "c").reserve(1024)
    a.settle(Usage(input_tokens=500, output_tokens=100))
    b.settle(None)
    assert load(tmp_path / "ledger.json") == a.calls + b.calls
    assert not a.calls[0]["reserved"] and b.calls[0]["reserved"]


# Run the prior sources in the agent sandbox to independently check the expected answers.
SOLUTIONS = {
    "calendar": """from availability import windows
blocks = json.load(open("busy.json"))
value = windows(blocks["ann"] + blocks["bob"], 690, 840, 30, 15)""",
    "game": """from geometry import hits
b = json.load(open("boxes.json"))
value = [i for i,enemy in enumerate(b["enemies"]) if hits(b["player"],enemy)]""",
    "versions": """from reader import contacts
value = contacts(open("contacts.csv").read())""",
    "vocabulary": """from fx import cents
value = [cents(x,r) for x,r in json.load(open("expenses.json"))]""",
    "compose": """from fx import cents
from pocket import parse
rates = json.load(open("rates.json"))
value = sum(cents(amount,rates[code]) for code,amount in parse(open("wallet.txt").read()))""",
    "negative": """value = [i for i in json.load(open("ids.json")) if len(i)==6 and i.isascii()
 and i.isdigit() and sum(map(int,i[:5]))%10 == int(i[-1])]""",
}


@pytest.mark.parametrize("case", CASES)
def test_use_prior_source_in_sandbox(case):
    projects, history, tree, prompt, expected, _ = inputs(
        Trial("haiku", "apply", case, 8, "search"), None
    )
    tree["verify.py"] = (
        "import json\n" + SOLUTIONS[case] + "\nprint(json.dumps(value))"
    ).encode()
    copy = [
        f"ws-git show {key}:{projects[key].entry} > {projects[key].entry}"
        for key in expected
    ]
    _, trace, output = solve(
        scripted("; ".join(copy + ["python verify.py > answer.json"]), "done"),
        {"max_tokens": 512, "max_steps": 3},
        prompt,
        tree,
        history=history,
        directory=Directory("search", projects),
    )
    assert grade_native(CASES[case], expected, False, trace, output)["passed"], trace[
        "messages"
    ][2]["parts"][0]["content"]


@pytest.mark.parametrize("arm", ["short", "rich", "isolated"])
def test_experimental_command_boundaries(arm):
    projects, history, tree, prompt, _, _ = inputs(
        Trial("luna", "apply", "game", 8, arm), None
    )
    isolated = arm == "isolated"
    _, trace, _ = solve(
        scripted(
            "ws-sessions ls --json; ws-sessions info session-001; ws-sessions search lunch",
            "done",
        ),
        {"max_tokens": 512, "max_steps": 3},
        prompt,
        tree,
        history={} if isolated else history,
        directory=None if isolated else Directory(arm, projects),
    )
    out = trace["messages"][2]["parts"][0]["content"]
    assert ("command not found" in out) == isolated
    assert ("session-001" in out) == (not isolated)
    assert "ranks matches" not in out
    assert (projects["session-001"].usage in out) == (arm == "rich")


def test_recorded_retrieval_and_paired_controls():
    from agex_lab.report import observations, pairs

    events = [
        {
            "command": "ws-sessions",
            "args": ["search", "card"],
            "query": "card",
            "results": ["a", "b"],
        },
        {"command": "ws-git", "args": ["show", "a:./"], "exit": 0},
        {"command": "ws-git", "args": ["show", "a:missing.py"], "exit": 1},
        {"command": "ws-git", "args": ["show", "b:cards.py"], "exit": 0},
    ]
    result = observations(events, [{"id": "a"}, {"id": "b"}], ["a"])
    assert result["first_query_all"] and not result["opened_all"]
    assert result["sources"] == [{"id": "b", "path": "cards.py"}]
    assert result["other_source"]
    rows = [
        {"model": "haiku", "case": "game", "arm": arm, "passed": value}
        for arm, value in [("isolated", False), ("short", True), ("rich", None)]
    ]
    assert list(pairs(rows, "isolated")) == ["short vs isolated (1 paired) +1 -0"]


def test_rescore_preserves_original_and_reuses_trials(tmp_path, monkeypatch):
    from agex_lab.report import summarize
    from agex_lab.runner import save

    args = parser().parse_args(
        [
            "interfaces",
            str(tmp_path),
            "--cases",
            "game",
            "--suites",
            "apply",
            "--arms",
            "isolated",
            "--models",
            "luna",
        ]
    )
    (trial,) = plan(args)
    monkeypatch.setattr(
        interfaces, "Live", lambda _: scripted("echo '[1,3,5]' > answer.json", "done")
    )
    execute(trial, tmp_path, 5, None, "docker")
    folder = tmp_path / trial.label
    save(folder / "grade.json", {"passed": False})
    interfaces.run(args)
    interfaces.run(args)
    summarize(tmp_path, rescore_native=True)
    assert load(folder / "grade.json") == {"passed": False}
    assert load(folder / "rescore.json")["passed"]
    assert load(tmp_path / "results.jsonl")["passed"]
    summarize(tmp_path)
    assert load(tmp_path / "results.jsonl")["rescored"]
    assert load(tmp_path / "results.jsonl")["passed"]
    args.budget = 6
    with pytest.raises(ValueError, match="changed"):
        interfaces.run(args)


def test_discovery_format_and_shell_diagnostics():
    from agex_lab.report import selection_matches, terminal_signals

    trace = {
        "messages": [
            {
                "role": "assistant",
                "parts": [
                    {
                        "kind": "tool_call",
                        "name": "terminal",
                        "args": {"command": "ws-sessions ls | jq ."},
                    }
                ],
            },
            {
                "role": "tool",
                "parts": [
                    {
                        "kind": "tool_result",
                        "name": "terminal",
                        "content": "[output truncated]\njq: error",
                    }
                ],
            },
            {
                "role": "assistant",
                "parts": [{"kind": "text", "text": '["a"]\nI found this.'}],
            },
        ]
    }
    signals = terminal_signals(trace)
    assert (
        signals["jq_attempt"]
        and signals["jq_errors"] == 1
        and signals["truncated"] == 1
    )
    assert selection_matches(trace, ["a"])
    assert not grade_native(CASES["game"], ["a"], True, trace, {})["passed"]


def test_transfer_uses_only_learning_sessions(tmp_path, monkeypatch):
    from agex_lab.runner import MODELS

    config = {
        "tasks": {
            f"{prefix}-T{i}": str(i)
            for prefix in ("E2-LS3", "E6-LS4")
            for i in range(1, 7)
        },
        "seed": 113,
    }
    manifest = {"model": MODELS["luna"], "config": config, "executor": "local"}
    monkeypatch.setattr(interfaces, "load", lambda _: manifest)

    def read(folder):
        if folder.parent.name == "describe":
            names = list(interfaces.split(config)[0].values())
            offset = int(folder.name) * 3
            return {
                "catalog.json": json.dumps(
                    {name: "description" for name in names[offset : offset + 3]}
                ).encode()
            }, {}
        assert folder.parent.name == "history" and int(folder.name[-1]) <= 3
        return {"solution.py": b"", "scheduling_policy.py": b""}, {}

    monkeypatch.setattr(interfaces, "restore_files", read)
    _, history, projects = interfaces.transfer_inputs(tmp_path, "luna")
    assert len(history) == len(projects) == 6
    with pytest.raises(ValueError, match="same model"):
        interfaces.transfer_inputs(tmp_path, "haiku")
    config["tasks"]["E3-LS3-T1"] = "reserved"
    with pytest.raises(ValueError, match="development"):
        interfaces.transfer_inputs(tmp_path, "luna")
