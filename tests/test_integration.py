import json
from contextlib import closing

import pytest
from nontainer import Store

from agex_lab.benchmark import ROOT
from agex_lab.integration import jobs, prepare
from agex_lab.runner import export_tree
from agex_lab.vendor_trial import grade


def test_matched_jobs():
    assert len(set(jobs("find"))) == 36
    assert len(set(jobs("install"))) == 6
    assert jobs("install") == jobs("update")


def test_real_commands_work_with_independent_grader(tmp_path):
    pytest.importorskip("nontainer.commons")
    job = ("luna", "postage", "managed")
    kw, _ = prepare(tmp_path, "install", job)
    with (
        closing(Store(memory=True)) as store,
        store.open("current", root=ROOT, mounts=kw["mounts"]) as ws,
    ):
        kw["directory"].register(ws)
        rows = json.loads(ws.terminal("ws-commons search postage --json").stdout)
        assert rows[0]["name"] == "postage"
        assert ws.terminal("ws-lib install postage")
        tree = export_tree(ws, kw["mounts"])
        assert grade("install", job, tree)["pinned"]
        assert all(not path.startswith("commons/") for path in tree)
