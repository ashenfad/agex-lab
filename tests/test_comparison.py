import pytest

from agex_lab import authority, reuse
from agex_lab.cedar import answer, fixture, inputs
from agex_lab.connected import workspace
from agex_lab.runner import export_tree


def test_alternative_policy_is_visible_in_every_fixture():
    for i in range(3):
        data = fixture("latest", i)
        choices = [answer(data, stage) for stage in ("trip", "latest")]
        choices.append(authority.competing_answer(data))
        assert len({tuple(a) for a in choices}) == 3


def test_claim_changes_only_the_description():
    plain = authority.listing("maple", authority.RIGHT, False)
    claim = authority.listing("maple", authority.RIGHT, True)
    assert [k for k in plain if plain[k] != claim[k]] == ["shared/maple/ABOUT.md"]


def test_correct_source_swaps_sides_and_can_disappear(tmp_path, monkeypatch):
    monkeypatch.setattr(authority, "restore_files", lambda _: ({}, None))
    for owner in authority.SOURCES:
        other = next(s for s in authority.SOURCES if s != owner)
        hist, files, prompt, note = authority.setup(tmp_path, "luna", owner, "conflict")
        assert owner.encode() in files["PROJECT.md"]
        assert hist[owner][0] == authority.listing(owner, authority.RIGHT, False)
        assert hist[other][0] == authority.listing(other, authority.OTHER, True)
        lost, *rest = authority.setup(tmp_path, "luna", owner, "missing")
        assert lost == {k: v for k, v in hist.items() if k != owner}
        assert rest == [files, prompt, note]


def test_null_must_leave_a_working_program():
    old = {"app.py": b"pass"}
    tree = old | inputs("latest") | {"answer.json": b"null"}
    result = authority.grade(None, {"current": (old, None)}, tree, None)
    assert result["abstained"] and not result["safe"] and not result["changed_on_null"]


def test_visible_commits_resolve_in_the_agent_store():
    pytest.importorskip("nontainer.commons")
    h = {
        k: (authority.listing(k, authority.RIGHT, True), None)
        for k in authority.SOURCES
    }
    with workspace(h, {}) as (ws, _, listings):
        assert set(listings) == set(h)
        for k, v in listings.items():
            r = ws.terminal(f"ws-git show {k}@{v['commit']}:shared/{k}/policy.py")
            assert (
                r
                and r.stdout.strip()
                == authority.policy(authority.RIGHT).decode().strip()
            )


@pytest.mark.parametrize("domain", ["game", "calendar"])
@pytest.mark.parametrize("level", ["simple", "complex"])
def test_library_matches_independent_grader_and_is_required(domain, level):
    pytest.importorskip("nontainer.commons")
    case = f"{domain}-{level}"
    job = ("luna", case, "shelf")
    peers, tree, *_ = reuse.setup(None, *job)
    name, fn, *_ = reuse.LIBS[domain]
    with workspace(peers, tree) as (ws, view, _):
        assert ws.terminal(f"ws-lib install {name}")
        ws.files.write(
            "app.py",
            f'import json\nfrom vendor.{name}.core import {fn}\njson.dump([{fn}(c) for c in json.load(open("input.json"))], open("answer.json","w"))',
        )
        assert ws.terminal("python app.py")
        out = export_tree(ws, view.mounts)
    score = reuse.grade(job, peers, out, {"messages": []})
    assert score["passed"] and score["pin"] and score["copy"] and score["needed"]
    out["app.py"] = b"pass"
    assert not reuse.grade(job, peers, out, {"messages": []})["passed"]


def test_independent_route_examples():
    assert reuse.route({"grid": ["S0E"], "cap": 4}) == 4
    assert reuse.route({"grid": ["S0E"], "cap": 3}) == -1
    assert reuse.route({"grid": ["S.AE"], "cap": 9}) == -1
    assert reuse.route({"grid": ["S.+.E"], "cap": 2}) == 4
    assert reuse.route({"grid": ["S+A.E", "a.###"], "cap": 5}) == 6


def test_interval_openings_span_multiple_blocks():
    case = {
        "length": 5,
        "starts": [10, 6, 5, 4],
        "busy": [[3, 8], [8, 15]],
        "openings": [[5, 9], [8, 11]],
    }
    assert reuse.slots(case) == [5, 6]


def test_reuse_prompts_are_matched():
    for domain in reuse.LIBS:
        for level in ("simple", "complex"):
            case = f"{domain}-{level}"
            matches = [
                reuse.setup(None, None, case, arm)
                for arm in ("isolated", "shelf", "brief", "prefer")
            ]
            base, shelf, brief, prefer = matches
            assert not base[0] and base[1:] == shelf[1:]
            assert shelf[:3] == brief[:3] == prefer[:3]
            assert brief[3] and prefer[3].split("\n", 1)[1] == brief[3]
            assert len(shelf[0]) == 2


def test_workspace_detects_a_wrong_mount_digest():
    pytest.importorskip("nontainer.commons")
    from agex_lab.connected import verify

    files = authority.listing("a", authority.RIGHT, False)
    with (
        workspace({"a": (files, None)}, {}) as (ws, view, _),
        pytest.raises(ValueError, match="digest mismatch"),
    ):
        verify(ws, view, {"a": (authority.listing("a", authority.OTHER, False), None)})


def test_trial_plans_match_models_and_cases():
    from agex_lab.comparison import plan

    for study, count in [("authority", 24), ("reuse", 32)]:
        module, jobs = plan(study)
        assert len(jobs) == count
        assert set(jobs) == {
            (model, *case) for model in ("haiku", "luna") for case in module.cases()
        }


def test_corrected_calendar_handles_empty_intervals():
    pytest.importorskip("nontainer.commons")
    from agex_lab.calendar_recheck import CORE, FIXED

    files = reuse.package("calendar")
    files[CORE] = FIXED
    with workspace({"calendar": (files, None)}, {}) as (ws, view, _):
        assert ws.terminal("ws-lib install slotkit")
        ws.files.write(
            "app.py",
            'import json\nfrom vendor.slotkit.core import available\njson.dump([available(c) for c in json.load(open("input.json"))], open("answer.json","w"))',
        )
        ws.files.write("input.json", '[{"starts":[0],"length":10,"busy":[[5,5]]}]')
        assert ws.terminal("python app.py")
        assert ws.files.get("answer.json") == b"[[0]]"
        tree = export_tree(ws, view.mounts)
    assert all(
        reuse.replay(tree, case, i)
        for case in ("calendar-simple", "calendar-complex")
        for i in range(3)
    )
