from collections import Counter
from contextlib import closing

import pytest
from agex.record import Usage
from nontainer import Store

from agex_lab.benchmark import ROOT
from agex_lab.ergonomics import MODELS, Meter, matched
from agex_lab.ergonomics_report import signals
from agex_lab.integration import prepare
from agex_lab.pilot import load


def test_matched_round():
    assert matched("install") == matched("update")
    ids = [
        (stage, *job)
        for stage in ("find", "install", "update")
        for job in matched(stage)
    ]
    assert len(ids) == len(set(ids)) == 56
    assert Counter(job[1] for job in ids) == {
        "luna": 24,
        "haiku": 24,
        "sol": 4,
        "sonnet": 4,
    }
    assert set(MODELS) == {"luna", "haiku"}


def test_mixed_model_ledger(tmp_path):
    cheap = Meter(tmp_path, "luna", "first")
    large = Meter(tmp_path, "sol", "second")
    cheap.reserve(200)
    large.reserve(200)
    large.settle(Usage(input_tokens=4000, output_tokens=200))
    cheap.settle(None)
    left, right = load(tmp_path / "ledger.json")
    assert left["reserved"] and left["label"] == "first"
    assert not right["reserved"] and right["label"] == "second"
    assert 0 < right["usd"] < left["usd"]


def test_hidden_shell_failure_is_counted():
    trace = {
        "messages": [
            {
                "parts": [
                    {
                        "kind": "tool_result",
                        "content": "find: unknown predicate: -prune\nok",
                    },
                    {
                        "kind": "tool_call",
                        "name": "terminal",
                        "args": {"command": "ws-commons ls --jsonl | grep mail"},
                    },
                ]
            }
        ]
    }
    metrics = signals(trace)
    assert metrics["prune_error"] and metrics["jsonl"]


def test_original_friction_in_one_workspace(tmp_path):
    module = pytest.importorskip("nontainer.commons")
    if "--jsonl" not in module.Commons.primer:
        pytest.skip("Requires the Round 7 editable stack")
    kw, _ = prepare(tmp_path, "install", ("sol", "postage", "managed"))
    with (
        closing(Store(memory=True)) as store,
        store.open("current", root=ROOT, mounts=kw["mounts"]) as ws,
    ):
        kw["directory"].register(ws)
        result = ws.terminal(
            'for d in /commons/post*; do cat "$d/ABOUT.md" | head -1; done'
        )
        assert result and result.stdout == "# postage\n"
        assert ws.terminal("ws-lib install postage")
        ws.provider.fs.write(ROOT + "/vendor/postage/__pycache__/omit", b"")
        paths = ws.terminal("find vendor -name __pycache__ -prune -o -type f -print")
        assert (
            paths and "__pycache__" not in paths.stdout and "rules.py" in paths.stdout
        )
        check = ws.terminal(
            """python -c 'from vendor import postage; from pathlib import Path; print(Path(postage.__file__).resolve())'"""
        )
        assert check and check.stdout.strip() == ROOT + "/vendor/postage/__init__.py"
        assert not ws.terminal("""python -c 'import json; print(json.__file__)'""")
