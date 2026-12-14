import json

import pytest

from agex_lab import upstream as u
from agex_lab import upstream_report as report
from agex_lab import upstream_trial as trial
from agex_lab.advertising import SOURCE, fixture
from agex_lab.benchmark import ROOT
from agex_lab.connected import workspace
from agex_lab.reuse import CAL_CODE
from agex_lab.runner import export_tree


def original():
    return {
        u.ABOUT: b"Calendar slots. never padded, never changed by openings. union of series blocks only. busy \xe2\x88\xaa (series blocks \xe2\x88\x92 openings)",
        u.CORE: b"""def _merge(items):
    return items

def _subtract(blocks, cuts):
    return [(x,x+1) for a,b in blocks for x in range(a,b) if not any(l<=x<r for l,r in cuts)]

def blocked(busy, series, openings):
    series = _subtract(series, openings)
    return _merge(busy + series)
"""
        + CAL_CODE.encode().replace(b"def available(", b"def solve("),
        "test_app.py": b"def main():\n    rng = random.Random(1)\n    blocked = busy[t] or (series[t] and not opened[t])",
    }


def test_repair_is_scoped_and_checks_its_source():
    files = original()
    patched = u.fix(files)
    assert patched != files and b"series = _subtract" in files[u.CORE]
    assert b"_subtract(_merge(busy + series), openings)" in patched[u.CORE]
    assert b"(busy[t] or series[t]) and not opened[t]" in patched["test_app.py"]
    assert b"union of all fixed and recurring blocks" in patched[u.ABOUT]
    with pytest.raises(ValueError):
        u.fix(patched)


def test_exactly_three_conditions_per_parent():
    jobs = set(u.jobs())
    assert len(jobs) == 42 and len(set(u.parents())) == 14
    for parent in u.parents():
        assert {j[-1] for j in jobs if j[:-1] == parent} == set(u.ARMS)
    assert {j[0] for j in jobs} == {"luna", "haiku"}


def test_only_primer_varies(tmp_path, monkeypatch):
    source = original()
    files = {
        "app.py": b"from libs.calendar_slots import solve as eligible_starts",
        "vendor/calendar_slots/__init__.py": source[u.CORE],
        "ws-libs.toml": b"pin",
    }
    trace = {"run_id": "history"}
    monkeypatch.setattr(u, "restore_files", lambda folder: (files, trace))
    monkeypatch.setattr(u, "provider", lambda base: source)
    monkeypatch.setattr(
        u.advertising_trial,
        "prepare",
        lambda *args: (
            {
                "history": {SOURCE: (source, None)},
                "primer": "primer",
                "prompt": "original",
            },
            {},
        ),
    )
    for parent in u.parents():
        specs = [u.setup(tmp_path, (*parent, arm)) for arm in u.ARMS]
        a, b, c = [trial.request(s) for s in specs]
        assert a | {"primer": b["primer"]} == b
        assert a | {"primer": c["primer"]} == c
        assert "bulletin" not in a["primer"] and u.EXAMPLE not in b["primer"]
        assert c["primer"] == b["primer"] + " " + u.EXAMPLE
        assert (specs[0]["trace"] is None) == (parent[1] == "matched")
        if parent[1:] == ("matched", "copy"):
            assert specs[0]["files"]["calendar_slots.py"] == source[u.CORE]
            assert "ws-libs.toml" not in specs[0]["files"]
        if parent[1] in ("note", "baseline") or parent[1:] == ("package", "luna"):
            assert specs[0]["sid"] != SOURCE
    assert "ws-libs.toml" in files


def test_live_pin_update_offline_replay_and_integrity():
    pytest.importorskip("nontainer.library_fs")
    peers = {SOURCE: (original(), None)}
    with workspace(peers, {}) as (ws, view, _):
        assert ws.terminal("ws-lib install calendar_slots")
        files = export_tree(ws, [*view.mounts, f"{ROOT}/libs"])
    body, answers = fixture("calendar", 0)
    files.update(
        {
            "input.json": body,
            "answer.json": json.dumps(answers).encode(),
            "app.py": b"""from libs.calendar_slots import solve
import json
out=[]
for row in json.load(open("input.json"))["teams"]:
    starts=solve(row)
    out.append([len(starts),min(starts) if starts else None])
json.dump(out,open("answer.json","w"))
""",
        }
    )
    spec = {"files": files, "trace": None, "peers": peers, "sid": SOURCE}
    with u.reopened(spec) as (ws, view, meta):
        assert report.binding(files, spec, meta) == ("old", u.PACKAGE)
        assert "revision-changed" in ws.terminal("ws-lib outdated").stdout
        assert ws.terminal("ws-lib update calendar_slots")
        assert not ws.terminal("ws-lib outdated").stdout
        saved = export_tree(ws, [*view.mounts, f"{ROOT}/libs"])
    score = report.score(spec, saved, {"messages": []}, meta)
    assert score["binding"] == "updated" and score["depends"] and score["passed"]
    saved["vendor/calendar_slots/__init__.py"] += b"# edit"
    assert report.binding(saved, spec, meta)[0] == "modified"
    saved["app.py"] = b"pass"
    assert not report.correctness(saved)["passed"]
