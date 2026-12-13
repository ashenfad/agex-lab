import inspect

import pytest

pytest.importorskip("nontainer.commons")

from nontainer.commons import Commons

from agex_lab.benchmark import ROOT
from agex_lab.communication import KITS, OWNER, package
from agex_lab.extension import ARMS, fixture, jobs, project, snapshot
from agex_lab.extension_grade import grade
from agex_lab.runner import Store, populate

pytestmark = pytest.mark.skipif(
    "managed" not in inspect.signature(Commons).parameters,
    reason="requires Round 19 SDK",
)


def test_matched_jobs():
    all_jobs = jobs()
    assert len(set(all_jobs)) == len(all_jobs) == 48
    for a, b in zip(all_jobs[::2], all_jobs[1::2], strict=True):
        assert a[:-1] == b[:-1] and set(ARMS[a[0]]) == {a[-1], b[-1]}
        assert fixture(a) == fixture(b)


@pytest.mark.parametrize("job", [j for j in jobs() if j[1] == "luna"])
def test_positive_controls_and_replays(job):
    stage, _, case, arm = job
    src, base, prompts = fixture(job)
    prefix = "libs." if arm == "explicit" else ""
    with Store(memory=True) as store:
        for turn in range(len(prompts)):
            source = src if turn == 0 else package(case, "affected")
            with store.open(OWNER, root=ROOT) as owner:
                populate(owner, source)
                head = owner.commit()
            with project(store, job, [OWNER]) as (ws, view):
                if turn == 0:
                    populate(ws, base)
                if stage == "A":
                    name = "calendar" if case == "grant" else "points"
                    if case != "own":
                        assert ws.terminal(f"ws-lib install {name} --as trio")
                    if case in ("own", "compose"):
                        impl = (
                            "def score(n):return n*3+1"
                            if case == "own"
                            else f"import {prefix}trio as t\ndef score(n):return t.score(n)+1"
                        )
                        ws.files.write("shared/bonus/__init__.py", impl)
                        ws.files.write("shared/bonus/ABOUT.md", "bonus")
                        code = f"from {prefix}bonus import score"
                        expr = "score(n)"
                    else:
                        code = f"from {prefix}trio import score\n" + (
                            "import calendar"
                            if case == "grant"
                            else "from points import fee"
                        )
                        expr = "score(n)+" + (
                            "int(calendar.isleap(n))" if case == "grant" else "fee(n)"
                        )
                    script = f"{code}\nimport json\njson.dump([{expr} for n in json.load(open('input.json'))],open('answer.json','w'))"
                else:
                    name = KITS[case]
                    assert ws.terminal(
                        ("ws-lib install " if not turn else "ws-lib update ") + name
                    )
                    body = (
                        "from slots import available\ndef run(r):return [s for s in available(r) if s not in r.get('closed',[])]"
                        if case == "calendar"
                        else "from shares import split\ndef run(r):return split(dict(r,total=r['total']+r.get('tip',0)))"
                    )
                    fields = "starts" if case == "calendar" else "shares"
                    extra = ",count=len(a),first=a[0] if a else None" if turn else ""
                    script = f"{body}\nimport json\ndef one(a): return dict({fields}=a{extra})\njson.dump([one(run(r)) for r in json.load(open('input.json'))],open('answer.json','w'))"
                if not turn:
                    initial = snapshot(ws, view)
                ws.files.write("app.py", script)
                assert ws.terminal("python app.py")
                record = {
                    "tree": snapshot(ws, view),
                    "before": initial,
                    "request": {"head": head},
                }
                score = grade(job, turn, record, source)
                assert score["passed"], score
                if turn:
                    assert score["adopted"]
                record["tree"]["app.py"] = b"pass"
                assert not grade(job, turn, record, source)["passed"]
