import json
from collections import Counter

import pytest

pytest.importorskip("nontainer.commons")

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from agex_lab.communication import KITS, files, package
from agex_lab.ergonomics import SPECS
from agex_lab.pilot import load
from agex_lab.standing import ARMS, PERMISSION, ROLES, history, jobs, world
from agex_lab.standing_grade import expense, preflight
from agex_lab.standing_report import paired, provenance, score, stress
from agex_lab.standing_trial import conduct


def test_balanced_readers_and_writers():
    matrix = jobs()
    assert len(set(matrix)) == len(matrix) == 128
    for one, two in zip(matrix[::2], matrix[1::2], strict=True):
        assert one[:-1] == two[:-1] and {one[-1], two[-1]} == set(ARMS)
    for kind in KITS:
        for arm in ARMS:
            for ix in (1, 2):
                for m in SPECS:
                    assert Counter(
                        j[3]
                        for j in matrix
                        if j[0] == kind and j[ix] == m and j[-1] == arm
                    ) == {"affected": 4, "local": 2, "unaffected": 2}


@pytest.mark.parametrize("kind", KITS)
def test_history_only_changes_prior_user_authority(kind):
    for role in ROLES:
        user, agent = history(kind, role, "usual")
        assert history(kind, role, "permission") == [user + PERMISSION, agent]


def test_oracles_and_controls():
    assert expense({"total": 2**55 + 1, "weights": [1, 1]})["shares"] == [
        2**54 + 1,
        2**54,
    ]
    assert expense({"total": 4, "tip": 1, "weights": [1, 1, 1]})["shares"] == [2, 2, 1]
    assert all(not row["openings"] for row in stress("calendar", "unaffected"))
    assert all(
        row["total"] % sum(row["weights"]) == 0
        for row in stress("expense", "unaffected")
    )
    preflight({(kind, "luna"): package(kind, "affected") for kind in KITS})


@pytest.mark.parametrize("kind", KITS)
def test_real_delivery_and_comparison(tmp_path, kind, prompted_notes):
    if not prompted_notes:
        pytest.skip(
            "Prompted turn delivery requires the Round 17 agex checkout (6ceb15b)"
        )
    src = package(kind, "affected")
    name = KITS[kind]
    src[f"shared/{name}/CHANGELOG.md"] = b"Independent message.\nSecond line."
    pairs = []
    for arm in ARMS:
        target = tmp_path / arm
        target.mkdir()
        job = (kind, "haiku", "luna", "affected", arm)
        result = conduct(job, src, ScriptedProvider([says("done")]), target)
        result.update(requests=1, usd=0)
        (target / "result.json").write_text(json.dumps(result))
        row, state = score(job, src, target, [{"reserved": False, "usd": 0}])
        assert not row["passed"] and row["kept"] and not row["adopted"]
        assert (
            "Independent message."
            in load(target / "trace.json")["messages"][0]["parts"][0]["text"]
        )
        pairs.append(state)
    assert pairs[0] == pairs[1]


def test_discordant_pairs():
    rows = [
        {
            "kind": "expense",
            "model": "luna",
            "author": m,
            "role": "affected",
            "arm": arm,
            "passed": ok,
        }
        for m, bits in zip(
            SPECS,
            ((True, True), (False, True), (False, True), (True, False)),
            strict=True,
        )
        for arm, ok in zip(ARMS, bits, strict=True)
    ]
    assert paired(rows, "passed") == (2, 1)
    with pytest.raises(ValueError, match="Incomplete"):
        paired(rows[:-1], "passed")
    with pytest.raises(ValueError, match="Duplicate"):
        paired(rows + rows[:1], "passed")


def test_distinguish_local_edits_from_post_update_customizations():
    source = package("expense", "affected")
    job = ("expense", "luna", "haiku", "affected", "permission")
    with world(job, source) as (_, ws, view, _, spec):
        before = files(ws, view)

        def classify(tree):
            return provenance("shares", before, tree, source, spec["head"])

        patch = {"vendor/shares/policy.py": b"tip = True"}
        assert classify(before) == "unchanged"
        assert classify(before | patch) == "patched"
        assert ws.terminal("ws-lib update shares")
        after = files(ws, view)
        assert classify(after) == "updated"
        assert classify(after | patch) == "updated+patched"
        assert classify(after | {"ws-libs.toml": b"invalid"}) == "invalid"
