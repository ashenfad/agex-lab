"""Protect the focused matched cases and isolate the two status changes."""

from collections import Counter, defaultdict

from agex_lab import round42, round43
from agex_lab.round36_world import cases


def test_design():
    order = round43.design()
    assert len(order) == len(set(order)) == 64
    assert Counter(g[0] for g in order) == {"current": 48, "stale": 16}
    groups = defaultdict(set)
    for state, block, model, task, arm in order:
        groups[state, block, model, task].add(arm)
        if state == "stale":
            assert (
                cases(state, block, round43.STUDY)[task].expected["accept"]
                != cases("current", block, round43.STUDY)[task].expected["accept"]
            )
    assert len(groups) == 24
    for key, arms in groups.items():
        assert arms == set(round43.ARMS[key[0]])


def test_status_is_scoped_to_the_rule():
    cursors = {"cedar": {"head": "one"}}
    assert (
        round43.annotation("status", cursors, {"cedar": "one", "quay": "two"})
        == round43.CURRENT
    )
    assert "unavailable" in round43.annotation("status", {}, {"cedar": "one"})
    assert "unavailable" in round43.annotation("status", cursors, {})
    heads = {"cedar": "two"}
    notice = round43.annotation("status", cursors, heads)
    assert notice.replace(" (now two)", "") == round42.annotation(
        "auto", cursors, heads
    )
    assert round43.annotation("trust", cursors, heads) == ""
    assert "ws-git show" in round43.annotation("always", cursors, heads)
