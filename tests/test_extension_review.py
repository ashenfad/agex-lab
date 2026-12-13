import inspect

import pytest

pytest.importorskip("nontainer.commons")

from nontainer.commons import Commons

from agex_lab.benchmark import ROOT
from agex_lab.communication import OWNER
from agex_lab.extension import fixture, project, snapshot
from agex_lab.extension_review import used_aliases
from agex_lab.runner import Store, populate


@pytest.mark.skipif(
    "managed" not in inspect.signature(Commons).parameters,
    reason="requires Round 19 SDK",
)
def test_replay_detects_second_alias_and_rejects_copied_math():
    job = ("A", "haiku", "workspace", "implicit")
    src, base, _ = fixture(job)
    with Store(memory=True) as store:
        with store.open(OWNER, root=ROOT) as owner:
            populate(owner, src)
            head = owner.commit()
        with project(store, job, [OWNER]) as (ws, view):
            populate(ws, base)
            assert ws.terminal("ws-lib install points")
            assert ws.terminal("ws-lib install points --as score_points")
            ws.files.write(
                "app.py",
                """import json
from points import fee
from score_points import score
rows = json.load(open("input.json"))
json.dump([score(n)+fee(n) for n in rows], open("answer.json","w"))
""",
            )
            tree = snapshot(ws, view)
    assert used_aliases(job, tree, head) == ["score_points"]
    tree["app.py"] = tree["app.py"].replace(b"score(n)", b"3*n")
    assert used_aliases(job, tree, head) == []
