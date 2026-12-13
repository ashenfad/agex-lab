import json

import pytest
from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import ModelStep, ToolCall

from agex_lab import returning
from agex_lab.ecosystem import ARMS, KINDS, WORK, Ecosystem
from agex_lab.pilot import load
from agex_lab.returning import Job, ReturningDirectory, grade, perform, plan
from agex_lab.runner import save, solve

DOCS = {
    "changelog.md": "New lunch RSVP service session-16.",
    "orientation.md": "All capabilities including retreat passes.",
}


def scripted(command, reply="done"):
    return ScriptedProvider(
        [
            ModelStep(
                tool_calls=(ToolCall(name="terminal", args={"command": command}),)
            ),
            ModelStep(text=reply),
        ]
    )


def test_complete_balanced_design():
    starts, curators, followups = plan(("luna", "haiku"), "luna")
    assert (len(starts), len(curators), len(set(followups))) == (6, 1, 120)
    for parent in starts:
        for kind in KINDS:
            assert {
                j.arm
                for j in followups
                if (j.kind, j.model, j.project) == (kind, parent.model, parent.project)
            } == set(ARMS)
    _, inputs, directory, history = returning.prepare(None, curators[0])
    assert directory is None and not history
    assert set(inputs) == {"directory.json"}
    assert b"F12" not in inputs["directory.json"]
    assert all(
        f.request not in str(inputs)
        for p in WORK.values()
        for f in p.followups.values()
    )


def test_phase_boundaries_and_resumption(tmp_path, monkeypatch):
    def start(meter):
        return scripted(
            """echo '{"oak":4,"ash":3,"elm":6}' > project.json; echo 'first note' > README.md""",
            "remember my first turn",
        )

    monkeypatch.setattr(returning, "Live", start)
    job = Job("luna", "start", "offsite")
    perform(tmp_path, 4, job)
    save(tmp_path / "publication.json", DOCS)
    for arm in ARMS:
        provider = scripted(
            """cat README.md; ws-service get session-16; echo '["F12","F16"]' > answer.json"""
        )
        monkeypatch.setattr(returning, "Live", lambda meter, p=provider: p)
        child = Job("luna", "resume", "offsite", "new", arm)
        perform(tmp_path, 4, child)
        folder = tmp_path / child.label
        assert load(folder / "grade.json")["passed"]
        assert (
            load(folder / "request.json")["parent"]
            == load(tmp_path / job.label / "trace.json")["run_id"]
        )
        first = str(provider.seen[0])
        assert "remember my first turn" in first
        assert "F12" not in first
        assert (DOCS["changelog.md"] in first) == (arm == "digest")
        assert (DOCS["orientation.md"] in first) == (arm == "orientation")
        assert ("bulletin:changelog.md" in first) == (arm == "pointer")
        assert (
            "first note"
            in load(folder / "trace.json")["messages"][2]["parts"][0]["content"]
        )


def test_service_visibility_and_equal_access():
    old = Ecosystem()
    assert not old.services and "session-16" not in old.history
    for arm in ARMS:
        current = ReturningDirectory(DOCS, arm)
        assert current.history == Ecosystem(publication=DOCS).history
        assert (
            current.history["bulletin"][0]["changelog.md"].decode()
            == DOCS["changelog.md"]
        )


SOLUTIONS = {
    "offsite": {
        "new": "value=sorted(set.intersection(*(set(data[k]) for k in reg)))",
        "existing": "value=sum(n*data[k] for k,n in reg.items())",
        "optional": "from availability import windows\nvalue=windows([(530,549),(588,616),(657,695),(748,765)],525,795,30,15)",
        "unrelated": "value=max(0,sum(reg.values())-12)",
    },
    "league": {
        "new": "value={k:v+data[k] for k,v in reg.items()}",
        "existing": "value=[data[k] for k in sorted(reg,key=reg.get,reverse=True)]",
        "optional": "from combos import bonus\nvalue={k:reg[k]+bonus(s) for k,s in {'sun':'XHHHHXH','moon':'HXHH','moss':'HHXHHH'}.items()}",
        "unrelated": "value={k:max(0,40-v) for k,v in reg.items()}",
    },
    "travel": {
        "new": "value=sum(n*data[k] for k,n in reg.items())",
        "existing": "value=sorted(k for k in reg if reg[k]>data[k])",
        "optional": "from fx import cents\nvalue=sum(cents(str(reg[k]),v) for k,v in {'EUR':'1.105','GBP':'1.235','JPY':'0.00685'}.items())",
        "unrelated": "value=sorted(k for k in reg if reg[k]%2)",
    },
}


@pytest.mark.parametrize("project", WORK)
@pytest.mark.parametrize("kind", KINDS)
def test_answer_key_via_sandbox(project, kind):
    directory = ReturningDirectory(DOCS, "silent")
    source = WORK[project].followups[kind].resource
    prefix = ""
    if kind == "new":
        prefix = f"ws-service get {source} > data.json; "
    if kind in ("existing", "optional"):
        name = next(iter(directory.history[source][0]))
        target = name if kind == "optional" else "data.json"
        prefix = f"ws-git show {source}:{name} > {target}; "
    program = "import json\nreg=json.load(open('project.json'))\n"
    if kind in ("new", "existing"):
        program += "data=json.load(open('data.json'))\n"
    program += SOLUTIONS[project][kind] + "\nprint(json.dumps(value))"
    files = {
        "project.json": json.dumps(WORK[project].active).encode(),
        "check.py": program.encode(),
    }
    _, trace, tree = solve(
        scripted(prefix + "python check.py > answer.json"),
        {"max_steps": 3, "max_tokens": 512},
        "verify",
        files,
        history=directory.history,
        directory=directory,
    )
    assert grade(Job("haiku", "resume", project, kind, "silent"), tree)["passed"], (
        tree.get("answer.json"),
        trace["messages"][2]["parts"][0]["content"],
    )


def test_scoring_distinguishes_missing_wrong_and_modified_register():
    job = Job("luna", "resume", "league", "existing", "silent")
    case = WORK[job.project]
    tree = {"project.json": json.dumps(case.active).encode()}
    assert grade(job, tree)["outcome"] == "invalid"
    tree["answer.json"] = b"null"
    assert grade(job, tree)["outcome"] == "abstained"
    tree["answer.json"] = b"[]"
    assert grade(job, tree)["outcome"] == "wrong"
    tree["answer.json"] = json.dumps(case.followups[job.kind].answer).encode()
    assert grade(job, tree)["passed"]
    tree["project.json"] = b"{}"
    assert not grade(job, tree)["passed"]


def test_counts_only_successful_reads():
    from agex_lab.returning_report import access

    events = [
        {"command": "ws-git", "args": ["show", "bulletin:changelog.md"], "exit": 0},
        {"command": "ws-git", "args": ["show", "session-06:passes.json"], "exit": 1},
        {"command": "ws-sessions", "args": ["search", "retreat"], "query": "retreat"},
        {"command": "ws-service", "args": ["get", "session-10"], "exit": 0},
    ]
    info = access(events, "session-06")
    assert info["directory"] and info["changelog"] and not info["target"]
    assert access(events, "session-10")["target"]
    assert not access(events, "session-12")["target"]
    assert access(events, None)["target"] is None
    events[1]["exit"] = 0
    assert access(events, "session-06")["target"]


def test_graded_pairs_require_same_model_project_and_followup():
    from agex_lab.returning_report import paired

    def cell(arm, passed, model="luna", project="offsite", kind="new"):
        return {
            "arm": arm,
            "passed": passed,
            "model": model,
            "project": project,
            "kind": kind,
        }

    rows = [
        cell("silent", False),
        cell("pointer", True),
        cell("pointer", False, "haiku"),
        cell("silent", True, kind="optional"),
        cell("silent", True, project="league"),
        cell("pointer", None, project="league"),
    ]
    assert paired(rows, "pointer", "silent") == {(False, True): 1}


def test_setup_freeze_and_resume_without_model_calls(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from agex_lab.cli import parser
    from agex_lab.returning_report import summarize

    monkeypatch.setattr(
        returning,
        "ProcessPoolExecutor",
        lambda **kwargs: ThreadPoolExecutor(max_workers=1),
    )
    real_plan = returning.plan

    def small_plan(models, author):
        starts, curator, workers = real_plan(models, author)
        return starts[:1], curator, workers[:5]

    monkeypatch.setattr(returning, "plan", small_plan)
    calls = []

    def provider(meter):
        calls.append(meter.label)
        if meter.label.startswith("start/"):
            return scripted(
                """echo '{"oak":4,"ash":3,"elm":6}' > project.json; echo register > README.md"""
            )
        if meter.label.startswith("curate/"):
            return scripted(
                "echo digest > changelog.md; echo orientation > orientation.md"
            )
        return scripted(
            """ws-service get session-16; echo '["F12","F16"]' > answer.json"""
        )

    monkeypatch.setattr(returning, "Live", provider)
    args = parser().parse_args(
        ["returning", str(tmp_path), "--models", "luna", "--setup-only"]
    )
    returning.run(args)
    assert len(calls) == 2 and not (tmp_path / "resume").exists()
    args.setup_only = False
    returning.run(args)
    returning.run(args)
    assert len(calls) == 7
    summarize(tmp_path)
    rows = [
        json.loads(s) for s in (tmp_path / "results.jsonl").read_text().splitlines()
    ]
    assert len(rows) == 5 and all(r["passed"] and r["target"] for r in rows)
    save(tmp_path / "publication.json", DOCS)
    with pytest.raises(ValueError, match="publication.json changed"):
        returning.run(args)
