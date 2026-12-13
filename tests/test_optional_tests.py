from unittest.mock import patch

import pytest

from agex_lab import optional_tests, primer_trial, runtime_trial
from agex_lab.commons import protocol
from agex_lab.runner import save


def test_optional_hint_only_changes_teaching_and_limits_models(tmp_path):
    pytest.importorskip("nontainer.commons")
    base = primer_trial.manifest()
    save(
        tmp_path / "manifest.json",
        base
        | {
            "study": "runtime",
            "teaching": runtime_trial.TEACHING,
            "code": base["code"] | protocol(["runtime_trial"]),
        },
    )
    jobs = [j for j in primer_trial.jobs() if j[0] in ("luna", "haiku")]
    for job in jobs:
        previous, request = runtime_trial.prepare(job)
        folder = tmp_path.joinpath(*job)
        folder.mkdir(parents=True)
        save(folder / "request.json", request)
        with patch.object(runtime_trial, "TEACHING", optional_tests.HINT):
            updated, record = runtime_trial.prepare(job)
        expected = (
            previous["primer"].removesuffix(runtime_trial.TEACHING)
            + optional_tests.HINT
        )
        assert updated == previous | {"primer": expected}
        assert record == request | {"primer": expected}
    plan = optional_tests.plan(tmp_path)
    assert plan["jobs"] == jobs and len(jobs) == 24
    assert set(plan["models"]) == {"luna", "haiku"}
    assert plan["teaching"] == optional_tests.HINT
    save(folder / "request.json", request | {"prompt": "changed"})
    with pytest.raises(ValueError, match="Unmatched baseline request"):
        optional_tests.plan(tmp_path)


def test_worker_restores_teaching(monkeypatch, tmp_path):
    old = runtime_trial.TEACHING

    def run(job, *, base):
        assert runtime_trial.TEACHING == optional_tests.HINT
        assert base == tmp_path
        raise RuntimeError("interrupted")

    monkeypatch.setattr(runtime_trial, "execute", run)
    with pytest.raises(RuntimeError, match="interrupted"):
        optional_tests.execute(("luna", "calendar", "info"), base=tmp_path)
    assert runtime_trial.TEACHING == old
