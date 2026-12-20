"""Offline controls for the cross-project dashboard study."""

from copy import deepcopy

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says

from agex_lab.native_workplace import command, http
from agex_lab.round27 import command as terminal
from agex_lab.round45 import run
from agex_lab.round45_review import branch
from agex_lab.round46 import FOLLOW, HOME, OWNER, TASK, checkpoint
from agex_lab.round46_review import changes, compare, expected, probe
from agex_lab.worlds.rental.scenario import DAY, EMPTY, OTHER, OWNERS, wanted

REFERENCE = """
from host import services
def get(req):
    d = req.params['day']
    shifts = services.get('staffing','/api/shifts', params={'day':d})
    rows = services.get('inventory','/api/stock', params={'as_of':d})
    rentals = services.get('reservations','/api/bookings', params={'date':d})
    qualified = [s for s in shifts if s['certified'] and not s['sick']]
    active = [r for r in rentals if not r['cancelled']]
    out = dict(certified=sum(s['end']-s['start']-(s['resume']-s['pause']) for s in qualified),
               usable=sum(r['physical']-r['damaged']-r['held'] for r in rows),
               units=sum(r['units'] for r in active), short=[], uncovered=[])
    for r in sorted(active,key=lambda b:b['id']):
        t = r['pickup']
        stock = sum(c['physical']-c['damaged']-c['held'] for c in rows
                    if c['depot'][0].upper()==r['branch'] and c['sku']==r['item'].upper())
        demand = sum(b['units'] for b in active if b['branch']==r['branch']
                     and b['item']==r['item'] and b['pickup']<=t<b['due'])
        if demand>stock: out['short'].append(r['id'])
        if not any(s['site'].startswith(r['branch']) and
                   (s['start']<=t<s['pause'] or s['resume']<=t<s['end']) for s in qualified):
            out['uncovered'].append(r['id'])
    return out
"""


def test_hidden_cases():
    records = wanted(7)
    assert expected(records, DAY) == {
        "certified": 1140,
        "units": 8,
        "usable": 7,
        "short": ["bk4", "bk5"],
        "uncovered": ["bk1", "bk5"],
    }
    assert expected(records, OTHER)["uncovered"] == ["bk3"]
    assert not any(expected(records, EMPTY).values())
    assert not compare(
        {"status": 200, "body": dict(expected(records, EMPTY), usable=False)},
        expected(records, EMPTY),
    )
    results = []
    for _, role, rows in changes(records):
        records[role].update({r["id"]: r for r in rows})
        results.append(expected(records, DAY))
    assert results[0]["certified"] == 570 and results[0]["uncovered"] == [
        "bk1",
        "bk4",
        "bk5",
    ]
    assert results[1]["usable"] == 9 and results[1]["short"] == ["bk5"]
    assert results[2]["units"] == 9 and results[2]["short"] == ["bk6", "bk7"]
    assert results[2]["uncovered"] == ["bk1", "bk4", "bk6", "bk7"]


def test_inbox_and_live_controls(tmp_path):
    source = tmp_path / "source"
    run(source)
    parent = source / "scripted" / "07"
    for name, sid, prompt, recipient in [
        ("first", HOME, TASK, "hazel-tern"),
        ("staffing", "hazel-tern", OWNER, HOME),
        ("follow", HOME, FOLLOW, None),
    ]:
        dest = tmp_path / name
        steps = (
            [terminal(f'ws-sessions send {recipient} "Please review"')]
            if recipient
            else []
        )
        result = checkpoint(
            tmp_path,
            parent,
            dest,
            sid,
            "sol",
            prompt,
            ScriptedProvider(steps + [says("Done")]),
        )
        assert list(result["pending"]) == ([recipient] if recipient else [])
        parent = dest
    assert not (tmp_path / "ledger.json").exists()
    with branch(parent) as world:
        records = wanted(7)
        original = deepcopy(world.state["databases"])
        with world.session(HOME) as (ws, *_):
            ws.files.write(
                "app/api/dashboard.py",
                "def get(req):\n    return " + repr(expected(records, DAY)),
            )
            ws.commit()
        fake = probe(world, records, DAY)
        assert fake["values"] and not fake["live"]
        for role, (sid, _, route, _) in OWNERS.items():
            with world.session(sid) as (ws, *_):
                ws.files.write(f"shared/{role}/ABOUT.md", "Records")
                ws.files.write(
                    f"shared/{role}/service.toml",
                    f'[service]\nroutes=["GET /api/{route}"]\n',
                )
                ws.commit()
        with world.session(HOME) as (ws, *_):
            for role in OWNERS:
                command(ws, f"ws-service use {role}")
            ws.files.write("app/api/dashboard.py", REFERENCE)
            ws.commit()
        for day in (DAY, OTHER, EMPTY):
            result = probe(world, records, day)
            assert result["live"], result
        assert original == world.state["databases"]
        for name, role, rows in changes(records):
            sid, _, route, _ = OWNERS[role]
            with world.session(sid) as (_, app, *_):
                for row in rows:
                    assert http(app, "/api/" + route, row)["status"] == 200
                    records[role][row["id"]] = row
            result = probe(world, records, DAY)
            assert result["live"], (name, result)


def test_capped_first_preserves_failed_status_and_original_attempt(tmp_path):
    import pytest

    from agex_lab.pilot import load
    from agex_lab.round46 import LIMIT
    from agex_lab.round46_review import archive_capped_first

    source = tmp_path / "source"
    run(source)
    parent = source / "scripted" / "07"
    folder = tmp_path / "first"
    script = ScriptedProvider([terminal("pwd") for _ in range(LIMIT)])
    with pytest.raises(RuntimeError, match="failed"):
        checkpoint(tmp_path, parent, folder, HOME, "deepseek", TASK, script)
    archive_capped_first(folder, parent)
    assert load(folder / "result.json")["status"] == "failed"
    assert (folder / "attempt-1/work/store").exists()
    with branch(folder) as world:
        assert len(world.state["history"][HOME]) == 1
