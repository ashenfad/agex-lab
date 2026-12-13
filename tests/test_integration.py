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
        tree = export_tree(ws, [*kw["mounts"], f"{ROOT}/libs"])
        assert grade("install", job, tree)["pinned"]
        assert all(not path.startswith("commons/") for path in tree)


def test_sdk_metadata_does_not_replace_source_or_revision():
    from agex_lab.discovery import revision
    from agex_lab.vendor_trial import LOCK, Vendor

    job = ("luna", "postage", "managed")
    source, files = Vendor("install", "managed").catalog["postage"]
    digest = revision(files)

    def pinned(sid, content):
        lock = (
            f'[libraries.postage]\nsource="{sid}"\nrevision="{content}"\n'
            'version="1.0.0"\ncommit="abc"\n'
        )
        return grade("install", job, {LOCK: lock.encode()})["pinned"]

    assert pinned(source, digest)
    assert not pinned("other:shared/postage", digest)
    assert not pinned(source, "0" * 64)
