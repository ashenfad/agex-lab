import json
from types import SimpleNamespace

import pytest
from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import ModelStep, ToolCall

from agex_lab import mounted, mounted_report, returning
from agex_lab.ecosystem import WORK
from agex_lab.interfaces import digest
from agex_lab.mounted import LOCAL, REMOTE, inputs
from agex_lab.pilot import load, restore_files
from agex_lab.returning import Job
from agex_lab.runner import save, solve


def agent(command):
    return ScriptedProvider(
        [
            ModelStep(
                tool_calls=(ToolCall(name="terminal", args={"command": command}),)
            ),
            ModelStep(text="ready"),
        ]
    )


@pytest.fixture
def original(tmp_path, monkeypatch):
    source = tmp_path / "original"
    docs = {
        "changelog.md": "Some new capabilities",
        "orientation.md": "Keep me out of the mount",
    }
    project = "league"
    first = Job("luna", "start", project)
    job = Job("luna", "resume", project, "new", "pointer")

    def provider(meter):
        if meter.label == first.label:
            return agent(
                f"""echo '{json.dumps(WORK[project].active)}' > project.json; echo 'Saved roster' > README.md"""
            )
        return agent("echo null > answer.json")

    monkeypatch.setattr(returning, "Live", provider)
    returning.perform(source, 4, first)
    save(source / "publication.json", docs)
    returning.perform(source, 4, job)
    return source, job


@pytest.mark.parametrize(
    "command,expected,read",
    [
        ("ls subscriptions/curator", "changelog.md", False),
        ("cat subscriptions/curator/orientation.md", "[exit code", False),
        (f"cat {LOCAL}", "Some new capabilities", True),
        (f"echo modified > {LOCAL}", "Read-only", False),
        (
            f"""python -c 'print(open("{LOCAL}").read())'""",
            "Some new capabilities",
            True,
        ),
        (
            f"""python -c 'open("{LOCAL}", "w").write("modified")'""",
            "PermissionError",
            False,
        ),
        ("echo test > result.txt", "", False),
    ],
)
def test_mount(original, command, expected, read):
    source, job = original
    request, tree, directory, history, mounts = inputs(source, job)
    previous = load(source / job.label / "request.json")
    previous["primer"] = previous["primer"].replace(REMOTE, LOCAL)
    assert previous == request
    provider = agent(command)
    _, trace, output = solve(
        provider,
        request["settings"],
        request["prompt"],
        tree,
        history=history,
        directory=directory,
        mounts=mounts,
    )
    observation = trace["messages"][2]["parts"][0]["content"]
    assert expected in observation
    assert "Keep me out" not in observation
    assert "Saved roster" in str(provider.seen[0])
    assert "Some new capabilities" not in str(provider.seen[0])
    assert any(e["command"] == "mount-read" for e in directory.events) == read
    assert not any(k.startswith("subscriptions/") for k in output)
    if "result.txt" in command:
        assert output["result.txt"] == b"test\n"


def test_refuse_changed_inputs(original):
    source, job = original
    with pytest.raises(ValueError, match="pointer"):
        inputs(source, Job("luna", "resume", "league", "new", "silent"))
    request = source / job.label / "request.json"
    save(request, {**load(request), "prompt": "different task"})
    with pytest.raises(ValueError, match="changed"):
        inputs(source, job)
    with pytest.raises(ValueError, match="separate"):
        mounted.run(SimpleNamespace(source=source, directory=source / "outputs"))


def test_paired_read_and_resume(original, monkeypatch, tmp_path, capsys):
    source, job = original
    base = tmp_path / "replay"
    base.mkdir()
    save(source / "parents.json", {})
    save(source / "manifest.json", {"study": "returning"})
    save(
        base / "manifest.json",
        {
            "study": "mounted-pointer",
            "source": digest((source / "manifest.json").read_bytes()),
            "models": ["luna"],
            "parents": {},
            "publication": load(source / "publication.json"),
        },
    )

    def provider(meter):
        answer = json.dumps(WORK["league"].followups["new"].answer)
        p = agent(f"cat {LOCAL}; ws-git show {REMOTE}; echo '{answer}' > answer.json")
        client = SimpleNamespace(timeout=SimpleNamespace(connect=5))
        return SimpleNamespace(
            model=SimpleNamespace(provider=SimpleNamespace(client=client)),
            stream=p.stream,
        )

    monkeypatch.setattr(mounted, "Live", provider)
    mounted.perform(source, base, 4, job)
    monkeypatch.setattr(mounted, "Live", lambda _: pytest.fail("already completed"))
    mounted.perform(source, base, 4, job)
    mounted_report.summarize(source, base)
    assert "1 wins, 0 losses" in capsys.readouterr().out
    result = load(base / "results.jsonl")
    assert result["local"] and result["remote"] and result["changelog"]
    assert result["shown"] and not result["previous_shown"]
    assert LOCAL not in restore_files(base / job.label)[0]
    assert not load(source / job.label / "grade.json")["passed"]
