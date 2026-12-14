import pytest

pytest.importorskip("nontainer.apps.skill")

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from agex_lab.benchmark import archive
from agex_lab.interfaces import digest
from agex_lab.runner import save
from agex_lab.sharing import (
    CONTROLS,
    GUIDES,
    conduct,
    initial_jobs,
    intro,
    message,
    reply,
)
from agex_lab.sharing_stages import history, validate
from agex_lab.workplace import OWNERS, REFERENCE, offer, prompt
from agex_lab.workplace_services import PRIMER, Lab


def test_guidance_is_the_only_producer_change():
    builds = initial_jobs()
    assert len(builds) == len(set(builds)) == 20
    for role in (*OWNERS, *CONTROLS):
        arms = {arm for _, arm, r, _ in builds if r == role}
        assert arms == (set(GUIDES) if role in CONTROLS else {"offer", "proactive"})
    assert intro("staffing", "ambient", "primer") == PRIMER + "\nprimer"
    assert len({intro("dashboard", arm, "primer") for arm in GUIDES}) == 1
    assert message("staffing", "build") == prompt("staffing")
    assert "Commons" not in message("staffing", "natural")
    assert "Commons" in message("staffing", "explicit")
    assert "Commons" not in message("dashboard", "natural")


def test_cross_session_reader_probes_real_rows_and_empty_day():
    files = {"app/api/records.py": REFERENCE}
    assert validate("staffing", files)["usable"] == []
    files.update(offer("staffing", "raw"))
    assert validate("staffing", files)["usable"] == ["staffing"]
    files["app/api/records.py"] = REFERENCE.replace(
        b"def get(req):",
        b"""def get(req):
    if req.params['day']=='2026-12-17': return [{'id':'fake'}]""",
    )
    assert validate("staffing", files)["usable"] == []


def test_resume_with_multiple_turns_and_full_tree(tmp_path):
    from types import SimpleNamespace

    args = SimpleNamespace(base=tmp_path, prior=tmp_path / "prior")
    saved = []
    for stage in ["build", "natural", "explicit"]:
        folder = tmp_path / "luna" / "offer" / "staffing" / stage
        folder.mkdir(parents=True)
        with Lab() as lab:
            trace, files, status = conduct(
                lab,
                ("luna", "offer", "staffing", stage),
                saved,
                ScriptedProvider([says(stage)]),
                folder,
            )
        assert reply(trace) == stage
        if stage == "build":
            files["app/api/records.py"] = REFERENCE
        assert files["app/api/records.py"] == REFERENCE
        blob = archive(files)
        (folder / "tree.tar").write_bytes(blob)
        save(folder / "trace.json", trace)
        save(folder / "result.json", {"status": status, "tree": digest(blob)})
        saved.append(folder)
        assert history(args, "luna", "offer", "staffing", stage) == saved


@pytest.mark.parametrize(
    "stage,credit",
    [("build", 3), ("yes", 3), ("natural", 2), ("explicit", 1), (None, 0)],
)
def test_credit_requires_a_working_read(stage, credit):
    from agex_lab.sharing_grade import provider_score

    stages = {
        k: {"declared": ["staffing"], "usable": ["staffing"] if k == stage else []}
        for k in ("build", "yes", "natural", "explicit")
    }
    assert provider_score(stages) == credit


def test_intervene_only_on_unavailable_sources(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from agex_lab import sharing_stages as stages

    args = SimpleNamespace(base=tmp_path, prior=tmp_path / "prior", stage="natural")
    monkeypatch.setattr(stages, "PAIRS", (("luna", "offer"),))
    for role in OWNERS:
        folder = tmp_path / "luna" / "offer" / role / "build"
        folder.mkdir(parents=True)
        save(folder / "result.json", {})
    yes = tmp_path / "luna" / "offer" / "staffing" / "yes"
    yes.mkdir()
    save(yes / "result.json", {})
    monkeypatch.setattr(stages, "check", lambda args, role, p: {"usable": p == yes})
    [(job, prior, peers)] = list(stages.tasks(args))
    assert job == ("luna", "offer", "inventory", "natural")
    assert len(prior) == 1 and not peers
