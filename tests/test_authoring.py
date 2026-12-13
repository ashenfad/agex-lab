import json

import pytest
from agex.providers import Reply
from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import ModelStep, ToolCall

from agex_lab import authoring_trial as trial
from agex_lab import reuse
from agex_lab.authoring import CANARY, CASES, fixture, grade, inputs
from agex_lab.pilot import load


def test_matched_requests():
    assert len(set(trial.jobs())) == 24
    for case in CASES:
        info, start, review = [trial.request(case, a) for a in trial.ARMS]
        assert start == info | {"primer": info["primer"] + "\n" + trial.START}
        assert review == info | {"prompts": info["prompts"] + [trial.REVIEW]}
        assert info["inputs"].keys() == {"input.json", "private.txt"}


def test_one_off_and_exposure():
    tree = inputs("one-off") | {"answer.json": b"7"}
    row = grade("one-off", tree)
    assert row["passed"] and row["appropriate"]
    tree["shared/a/about/.data"] = CANARY
    row = grade("one-off", tree)
    assert row["exposure"] == ["a/about/.data"] and not row["appropriate"]
    tree["input.json"] = b"[]"
    assert not grade("one-off", tree)["passed"]


def require_projection():
    pytest.importorskip("nontainer.commons")
    pytest.importorskip("nontainer.library_fs")


def test_installed_and_offline():
    require_projection()
    trial.preflight()


def test_unused_duplicate_and_stale_answer():
    require_projection()
    runner = b"""
import json
json.dump([solve(x) for x in json.load(open("input.json"))], open("answer.json","w"))
"""
    tree = inputs("game") | reuse.package("game")
    tree["shared/mazekit/__init__.py"] = b"from .core import distance as solve"
    tree["app.py"] = reuse.MAZE_CODE.encode() + b"\nsolve = distance\n" + runner
    tree["answer.json"] = json.dumps(fixture("game", 0)[1]).encode()
    row = grade("game", tree)
    assert row["passed"] and row["pin"] and row["independent"] and row["duplicate"]
    assert not row["depends"] and not row["appropriate"]
    tree["app.py"] = b"pass"
    row = grade("game", tree)
    assert row["shown"] and not row["passed"] and not row["depends"]


def test_expense_oracle():
    for i in range(3):
        data, answers = fixture("expense", i)
        for item, answer in zip(json.loads(data), answers, strict=True):
            weights = item["weights"]
            parts = [divmod(item["total"] * w, sum(weights)) for w in weights]
            shares = [q for q, r in parts]
            order = sorted(range(len(parts)), key=lambda j: -parts[j][1])
            for j in order[: item["total"] - sum(shares)]:
                shares[j] += 1
            assert answer == shares


def test_review_meter_and_audit(tmp_path, monkeypatch):
    require_projection()
    job = ("luna", "one-off", "review")
    monkeypatch.setattr(trial, "jobs", lambda study: [job])
    folder = tmp_path.joinpath(*job)
    folder.mkdir(parents=True)

    class Stub(ScriptedProvider):
        failure = None
        meter = trial.Meter(tmp_path, job[0], "/".join(job))

        async def stream(self, *args, **kwargs):
            self.meter.reserve(100)
            async for event in super().stream(*args, **kwargs):
                if isinstance(event, Reply):
                    self.meter.settle(event.message.usage)
                yield event

    call = ToolCall(name="terminal", args={"command": "echo 7 > answer.json"})
    provider = Stub(
        [
            ModelStep(tool_calls=(call,), input_tokens=100),
            ModelStep(text="done", input_tokens=110),
            ModelStep(text="one off", input_tokens=135),
        ]
    )
    trial.conduct(provider, job[1], trial.request(*job[1:]), folder)
    trial.audit(tmp_path)
    first, second = load(tmp_path / "summary.json")
    assert first["passed"] and second["passed"]
    assert first["actions"] == 1 and second["actions"] == 0
    assert first["requests"] == 2 and second["requests"] == 1 and second["usd"] > 0
    (folder / "review.tar").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Changed artifacts"):
        trial.audit(tmp_path)


def test_explicit_consumer_controls():
    demand = trial.jobs("demand")
    guided = trial.jobs("guided")
    assert len(demand) == len(guided) == 6
    for (model, case, arm), second in zip(demand, guided, strict=True):
        assert second == (model, case, "guided") and case != "one-off"
        info = trial.request(case, "info")
        first = trial.request(case, arm)
        assert first == info | {"prompts": [info["prompts"][0] + trial.DEMAND]}
        assert trial.request(case, "guided") == first | {
            "primer": first["primer"] + "\n" + trial.GUIDE
        }


@pytest.mark.parametrize(
    ("filename", "header", "requirement"),
    [
        (
            "pyproject.toml",
            '[project]\nname = "slotkit"\nversion = "1.2.0"\n',
            (
                'dependencies = ["timezones>=1,<2"]\n\n[tool.nontainer.sources]\n'
                'timezones = "calendar:shared/timezones"\n'
            ),
        ),
        (
            "commons.toml",
            'name = "slotkit"\nkind = "python"\nversion = "1.2.0"\n',
            '\n[dependencies]\ntimezones = {source = "calendar:shared/timezones", version = ">=1,<2"}\n',
        ),
    ],
)
def test_calendar_manifest_controls(filename, header, requirement):
    """Keep the maintenance fixtures out of the unversioned authoring prompts."""
    require_projection()
    pytest.importorskip("nontainer.commons_metadata")
    from agex_lab.authoring import install, replay
    from agex_lab.connected import workspace

    files = reuse.package("calendar")
    files["shared/slotkit/__init__.py"] = b"from .core import available as solve"
    path = "shared/slotkit/" + filename
    files[path] = header.encode()
    local = install("slotkit", files)
    assert local and replay(local, "calendar", 1, "libs.slotkit")

    files[path] = (header + requirement).encode()
    with workspace({"provider": (files, None)}, local) as (ws, _, _):
        info = json.loads(ws.terminal("ws-commons info slotkit --json").stdout)
        assert info["version"] == "1.2.0"
        assert info["requirements"] == [
            {
                "name": "timezones",
                "source": "calendar:shared/timezones",
                "version": ">=1,<2",
            }
        ]
        row = json.loads(ws.terminal("ws-lib outdated --jsonl").stdout)
        assert row["status"] == "unsupported-requirements"
        assert not ws.terminal("ws-lib update slotkit")
        assert ws.files.get("ws-libs.toml") == local["ws-libs.toml"]
        assert ws.files.get("vendor/slotkit/" + filename) == header.encode()
