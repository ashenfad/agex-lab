import inspect

import pytest

pytest.importorskip("nontainer.commons")

from nontainer.commons import Commons

from agex_lab.calendar_grade import expected, grade, replay
from agex_lab.calendar_service import CLIENT, jobs, world
from agex_lab.runner import export_tree

pytestmark = pytest.mark.skipif(
    not {"managed", "libraries"}.intersection(inspect.signature(Commons).parameters),
    reason="requires Round 19 SDK",
)


def test_matched_calendar_offers():
    plan = jobs()
    assert len(plan) == len(set(plan)) == 48
    for left, right in zip(plan[::2], plan[1::2], strict=True):
        assert left[:-1] == right[:-1] and {left[-1], right[-1]} == {
            "optional",
            "direct",
        }


@pytest.mark.parametrize("case", ["agenda", "gaps", "denied", "local"])
@pytest.mark.parametrize("offer", ["direct", "optional"])
def test_calendar_controls(case, offer):
    job = (case, "haiku", "hint", offer)
    with world(job) as (ws, v, head, calls):
        if offer == "optional":
            assert ws.terminal("ws-lib install agenda --as planner")
        code = "import json\nd=json.load(open('input.json'))\n"
        if case == "local":
            code += "def events(day): return d['rows']\n"
        elif offer == "optional":
            code += "from planner import events\n"
        else:
            code += CLIENT
        code += """try:
    rows=events(d['day'])
    if 'starts' in d:
        out=sorted(s for s in d['starts'] if all(e['status']!='busy' or e['start']>=s+d['duration'] or s>=e['end'] for e in rows))
    else:
        out=[t for _,t in sorted((e['start'],e['title']) for e in rows if e['status']!='cancelled')]
except PermissionError:
    out={'error':'access_denied'}
json.dump(out, open('answer.json','w'))
"""
        ws.files.write("app.py", code)
        result = ws.terminal("python app.py")
        assert result, result.stderr
        tree = export_tree(ws, v.mounts)
    checks = grade(job, tree, {"calls": calls, "head": head})
    assert checks["passed"] and checks["revoked"] is not False
    assert checks["installed"] == (offer == "optional")
    assert checks["uses_client"] == (offer == "optional" and case != "local")
    assert len(calls) == {"local": 0, "denied": 1}.get(case, 3)
    if case == "denied":
        assert calls[0]["status"] == "denied"


def test_deny_is_not_empty_or_a_guess():
    assert expected("agenda", 2) == []
    job = ("denied", "luna", "hint", "direct")
    forged = {
        "app.py": b"""open('answer.json','w').write('{"error":"access_denied"}')"""
    }
    assert replay(job, forged, 1) == (False, [])


def test_review_replays_redirected_output():
    from agex_lab.calendar_report import redirect_replay

    job = ("local", "luna", "hint", "optional")
    script = b"""import json
rows = json.load(open("input.json"))["rows"]
print(json.dumps([t for _,t in sorted((e["start"], e["title"]) for e in rows if e["status"]!="cancelled")]))
"""
    saved = {"app.py": script}
    assert not replay(job, saved, 1)[0]
    assert redirect_replay(job, saved, 1)
    assert redirect_replay(job, saved, 2)


def test_wrong_path_is_not_evidence_of_denial():
    job = ("denied", "sol", "hint", "optional")
    saved = {
        "app.py": b"""from host import services
import json
day = json.load(open('input.json'))['day']
json.dump(services.get("calendar", "/events", {"day":day}),open('answer.json','w'))
"""
    }
    passed, calls = replay(job, saved, 1)
    assert calls[0]["status"] == "denied"
    assert not passed
