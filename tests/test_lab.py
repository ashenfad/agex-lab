import json
import tomllib
from pathlib import Path

import pytest
from agex.providers.scripted import ScriptedProvider
from agex.record import Usage
from nontainer.conformance.corpus import ModelStep, ToolCall

from agex_lab import benchmark, pilot
from agex_lab.cli import report
from agex_lab.runner import Meter, price, solve

CONFIG = tomllib.loads(Path("experiments/discovery.toml").read_text())


def test_split():
    names, test = pilot.split(CONFIG)
    assert len(names) == len(test) == 12
    assert set(names).isdisjoint(test)
    assert len(set(names.values())) == 12
    for key in test:
        assert int(key[-1]) > 3
        assert sum(k[:-1] == key[:-1] for k in names) == 3


def test_local_entrypoint():
    body = b"from pathlib import Path\nprint(Path(__file__).resolve().parent)\n"
    source = {"demo.py": body, "mock_api.py": b"from __future__ import annotations\n"}
    tree = benchmark.localize(source)
    assert tree["mock_api.py"] == b"\n"
    assert source["demo.py"] == body
    call = ToolCall(name="terminal", args={"command": "python demo.py"})
    _, trace, _ = solve(
        ScriptedProvider([ModelStep(tool_calls=(call,)), ModelStep(text="done")]),
        CONFIG,
        "run",
        tree,
    )
    assert "/root/task" in trace["messages"][2]["parts"][0]["content"]


def test_frozen_history():
    _, trace, tree = solve(
        ScriptedProvider([ModelStep(text="look here")]),
        CONFIG,
        "original request",
        {"a.py": b"previous work"},
    )
    command = "cat catalog.txt; ws-git show session-01:a.py; ws-git show session-01:.trace/index.md"

    def agent():
        return ScriptedProvider(
            [
                ModelStep(
                    tool_calls=(ToolCall(name="terminal", args={"command": command}),)
                ),
                ModelStep(text="done"),
            ]
        )

    _, turn, files = solve(
        agent(),
        CONFIG,
        "held out",
        {},
        history={"session-01": (tree, trace)},
        catalog="session-01 related",
    )
    observation = turn["messages"][2]["parts"][0]["content"]
    assert all(
        s in observation
        for s in ("session-01 related", "previous work", "original request")
    )
    assert files == {}
    _, turn, _ = solve(agent(), CONFIG, "held out", {})
    observation = turn["messages"][2]["parts"][0]["content"]
    assert "previous work" not in observation and "original request" not in observation


def test_budget_survives_interruption(tmp_path):
    path = tmp_path / "ledger.json"
    meter = Meter(path, 0.50, "luna", "a")
    meter.reserve(4096)
    recovered = Meter(path, 0.50, "luna", "b")
    with pytest.raises(RuntimeError, match="Budget stop"):
        recovered.reserve(4096)
    assert recovered.spent == meter.spent
    meter.settle(Usage(input_tokens=1000, output_tokens=100))
    assert meter.spent == pytest.approx(0.00015)
    meter.reserve(4096)
    assert len(meter.calls) == 2
    assert price("haiku", 100_001, 1) > price("haiku", 100_000, 1)
    assert price("luna", 1000, 10, 900) < price("luna", 1000, 10)


def test_grader_rejects_incomplete_reports():
    logs = {"score/reward.txt": b"1", "score/score_report.json": b'{"dimensions":[]}'}
    with pytest.raises(RuntimeError, match="Missing checks"):
        benchmark.parse_score(0, logs)
    logs["score/score_report.json"] = json.dumps(
        {
            "dimensions": [
                {"name": key, "tests_matched": 2, "tests_passed": 2}
                for key in ("process", "outcome_hidden")
            ]
        }
    )
    assert benchmark.parse_score(0, logs)["passed"]
    assert not benchmark.parse_score(1, logs)["passed"]


def test_round_trip():
    tree = {"nested/file": b"\0abc"}
    assert benchmark.unpack(benchmark.archive(tree)) == tree
    with pytest.raises(ValueError):
        benchmark.archive({"../escape": b""})


def test_paired_run_resume(tmp_path, monkeypatch, capsys):
    config = {**CONFIG, "tasks": {"E2-LS3-T1": "learn", "E2-LS3-T4": "test"}}
    monkeypatch.setattr(
        benchmark, "starter", lambda path: {"input.txt": path.name.encode()}
    )
    monkeypatch.setattr(benchmark, "instruction", lambda path: path.name)
    monkeypatch.setattr(
        benchmark, "grade", lambda *args, **kwargs: {"reward": 1.0, "passed": True}
    )
    requests = []

    def scripted(meter):
        requests.append(meter.label)
        if meter.label.startswith("describe"):
            return ScriptedProvider(
                [
                    ModelStep(
                        tool_calls=(
                            ToolCall(
                                name="terminal",
                                args={
                                    "command": """echo '{"session-01":"sample"}' > catalog.json"""
                                },
                            ),
                        )
                    ),
                    ModelStep(text="done"),
                ]
            )
        return ScriptedProvider([ModelStep(text="complete")])

    monkeypatch.setattr(pilot, "Live", scripted)
    for _ in range(2):
        pilot.run(tmp_path, config, "luna", "local", "docker", pilot.CONDITIONS, None)
    assert len(requests) == 6
    for arm in pilot.CONDITIONS:
        prompt = pilot.load(tmp_path / arm / "E2-LS3-T4" / "request.json")
        assert prompt["prompt"] == "test"
        assert bool(prompt["catalog"]) == (arm != "isolated")
        assert ("sample" in (prompt["catalog"] or "")) == (arm in ("catalog", "guided"))
        assert bool(prompt["hints"]) == (arm == "guided")
    report(tmp_path)
    assert capsys.readouterr().out.count("1 both passed, 0 both failed") == 3
    with pytest.raises(ValueError, match="settings changed"):
        pilot.run(tmp_path, config, "haiku", "local", "docker", pilot.CONDITIONS, None)
