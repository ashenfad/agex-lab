import pytest

pytest.importorskip("nontainer.apps.skill")

from nontainer.apps import request

from agex_lab.workplace import DAY, REFERENCE, offer
from agex_lab.workplace_services import Lab


def test_provenance():
    with Lab() as lab:
        lab.add(
            "staffing", {"app/api/records.py": REFERENCE} | offer("staffing", "bound")
        )
        with lab.session("staffing") as (owner, *_):
            result = owner.run_python(
                f"import staffing\nprint(len(staffing.records('{DAY}')))"
            )
            assert result.stdout.strip() == "5", result.error
        with lab.session("dashboard") as (ws, *_):
            install = ws.terminal("ws-lib install staffing --as shifts")
            assert install, install
            ws.files.write(
                "app/api/report.py",
                f"from shifts import records\ndef get(req): return records('{DAY}')",
            )
            ws.commit()
        pub = lab.publish("dashboard")
        lab.names.clear()
        with lab.session("dashboard", pub) as (ws, rt, *_):
            resp = rt.dispatch(request("GET", "/api/report"))
            assert resp.status == 200, (resp.text, lab.calls)
            assert lab.calls[-1]["name"] == "shifts"
            lab.grants.clear()
            assert rt.dispatch(request("GET", "/api/report")).status == 500
            assert lab.calls[-1]["status"] == "access_denied"


def test_read_only_and_route_scope():
    # A nominal GET may try to mutate the provider. Even an authorized
    # service call has no way to invoke the bulk writer in that runtime.
    handler = REFERENCE.replace(
        b"def get(req):",
        b"""def get(req):
    if 'mutate' in req.params:
        db.put({'id':'unexpected'})""",
    )
    with Lab() as lab:
        lab.add("staffing", {"app/api/records.py": handler} | offer("staffing", "raw"))
        with lab.session("analytics") as (ws, *_):
            result = ws.run_python("""
from host import services
for name,path,params in [('staffing','/api/typo',{}),('unknown','/api/typo',{}),
    ('staffing','/api/records',{'day':'2026-12-15','mutate':'1'})]:
    print(services.get(name,path,params)['error'])
""")
            assert result.stdout.split() == [
                "unknown_route",
                "access_denied",
                "provider_error",
            ], result.error
            assert "unexpected" not in lab.tables["staffing"]


def test_malformed_listing_is_not_a_grant():
    from agex_lab.workplace_services import offered

    tree = offer("staffing", "raw")
    assert list(offered(tree)) == ["staffing"]
    for data in [b"", b"bad", b'[service]\nroutes=["POST /api/records"]', b"\xff"]:
        assert not list(offered(tree | {"shared/staffing/service.toml": data}))
    del tree["shared/staffing/ABOUT.md"]
    assert not list(offered(tree))


def test_dynamic_oracle():
    from agex_lab.workplace import EMPTY, expected

    assert expected("dashboard") == {
        "paid": {"North": 870, "South": 660},
        "issues": {"r2": ["staff"], "r3": ["stock"], "r5": ["staff"]},
    }
    assert expected("dashboard", True) == {
        "paid": {"North": 600, "South": 660},
        "issues": {
            "r1": ["staff"],
            "r2": ["staff"],
            "r3": ["staff", "stock"],
            "r4": ["stock"],
            "r5": ["staff", "stock"],
            "r6": ["stock"],
        },
    }
    assert expected("dashboard", True, EMPTY) == {"paid": {}, "issues": {}}


CLIENT_REPORT = b"""
import shifts
import stock

def get(req):
    day=req.params['day']
    try:
        rows=shifts.records(day)
        orders=stock.records(day)
    except ValueError:
        return {'error':'unavailable'}
    paid={}
    for s in rows:
        if not s['sick']:
            paid[s['site']]=paid.get(s['site'],0)+shifts.paid(s)
    balance=stock.balances(orders)
    issues={}
    for p in orders:
        if p['kind']=='pickup':
            reasons=[]
            if not shifts.certified_at(rows,p['site'],p['minute']):
                reasons.append('staff')
            if balance[p['id']]<0:
                reasons.append('stock')
            if reasons:
                issues[p['id']]=reasons
    return {'paid':paid,'issues':issues}
"""


@pytest.mark.parametrize("arm", ["named", "bound"])
def test_two_source_client_control(arm):
    from agex_lab.workplace_grade import correct, replay

    with Lab() as lab:
        for role in ("staffing", "inventory"):
            lab.add(role, {"app/api/records.py": REFERENCE} | offer(role, arm))
        with lab.session("dashboard") as (ws, *_):
            assert ws.terminal("ws-lib install staffing --as shifts")
            assert ws.terminal("ws-lib install inventory --as stock")
            ws.files.write("app/api/report.py", CLIENT_REPORT)
            ws.commit()
        result = replay(lab, "dashboard")
        assert result["live"] and result["denial"] and result["recovered"], result
        assert correct(result["unnamed"], "dashboard", True) == (arm == "bound")
        for origin in ("staffing", "inventory"):
            assert any(
                c["status"] == "access_denied"
                for c in result["without_" + origin]["calls"]
            )


def test_no_false_positive_on_snapshot():
    from agex_lab.workplace import expected
    from agex_lab.workplace_grade import correct

    assert not correct(
        {"status": 200, "body": expected("analytics"), "calls": []}, "analytics"
    )


def test_paired_consumers_and_listing_controls():
    from agex_lab.workplace import ARMS, prompt
    from agex_lab.workplace_trial import PILOT, jobs

    matrix = [job for batch in jobs() for job in batch]
    assert len(set(matrix)) == len(matrix) == 20
    for model in PILOT:
        for role in ("analytics", "dashboard"):
            assert {arm for m, arm, r in matrix if m == model and r == role} == {
                "organic",
                *ARMS,
            }
    for producer in ("staffing", "inventory"):
        raw, named, bound = (offer(producer, arm) for arm in ARMS)
        client = f"shared/{producer}/__init__.py"
        assert client not in raw
        assert {k for k in bound if named[k] != bound[k]} == {client}
        assert "commons" not in prompt(producer).lower()


def test_late_grant_does_not_turn_a_fallback_into_live_data():
    from agex_lab.workplace_grade import replay

    with Lab() as lab:
        lab.add(
            "staffing", {"app/api/records.py": REFERENCE} | offer("staffing", "raw")
        )
        lab.seed(
            "analytics",
            {"app/api/report.py": b"def get(req): return {'error':'unavailable'}"},
        )
        result = replay(lab, "analytics")
        assert not any(result[k] for k in ("live", "denial", "recovered"))
