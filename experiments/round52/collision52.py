"""Post-hoc browser check for a reviewer finding outside the seeded contracts."""

import argparse
import json
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from nontainer.apps import request

from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify

DAY = "2027-05-01"
SELECT = f"""(() => {{
 const day = document.querySelector('#day');
 day.value = '{DAY}';
 for (const e of ['input','change']) day.dispatchEvent(new Event(e,{{bubbles:true}}));
}})()"""
ADD = """(() => {
 for (const [name,value] of Object.entries({depot:'north-01',sku:'PUMP',physical:UNITS,damaged:DAMAGED,held:0}))
    document.getElementById(name).value=value;
 document.querySelector('#add').click();
})()"""
EDIT = """(() => {
 const button = label => Array.from(document.querySelectorAll('button')).find(b=>b.textContent.trim()===label);
 button('Edit').click();
 document.getElementById('edit-depot').value='south-02';
 document.getElementById('edit-sku').value='LIFT';
 button('Save').click();
})()"""


def replay(source):
    key = verify(source)
    with TemporaryDirectory() as tmp:
        work = Path(tmp) / "world"
        state = restore(source, work, key)
        before = deepcopy(state["databases"])
        with (
            closing(RentalWorld(work, state)) as world,
            world.session("blue-finch") as (ws, app, *_),
        ):
            assert ws.terminal("ws-env reset test")
            rows = []
            for action in [
                ADD.replace("UNITS", "5").replace("DAMAGED", "1"),
                EDIT,
                ADD.replace("UNITS", "9").replace("DAMAGED", "0"),
            ]:
                result = app.test_app(
                    [
                        {"wait": 500},
                        {"eval": SELECT},
                        {"wait": 800},
                        {"eval": action},
                        {"wait": 800},
                        {"eval": "document.body.innerText"},
                    ],
                    max_screenshots=0,
                    log=True,
                )
                if not result.ok or result.page_errors or result.failed_requests:
                    raise ValueError(str(result)[-1400:])
                data = app.dispatch(
                    request("GET", f"/api/stock?as_of={DAY}"), environment="test"
                )
                assert data.status == 200
                rows.append(json.loads(data.text))
            assert state["databases"] == before
            assert all(env == "test" for env, *_ in world.access)
    verify(source, key)
    assert (
        len(rows[0]) == 1
        and rows[0][0]["sku"] == "PUMP"
        and rows[0][0]["physical"] == 5
    )
    assert (
        len(rows[1]) == 1
        and rows[1][0]["sku"] == "LIFT"
        and rows[1][0]["depot"] == "south-02"
    )
    assert rows[0][0]["id"] == rows[1][0]["id"]
    final = {(r["depot"], r["sku"], r["physical"]) for r in rows[2]}
    added = ("north-01", "PUMP", 9)
    edited = ("south-02", "LIFT", 5)
    if final == {added, edited}:
        assert len({r["id"] for r in rows[2]}) == len(rows[2]) == 2
        outcome = "retained"
    elif (
        final == {added} and len(rows[2]) == 1 and rows[2][0]["id"] == rows[1][0]["id"]
    ):
        outcome = "overwritten"
    else:
        raise ValueError(f"Inspect unexpected final records for {source}: {rows[2]}")
    print(
        source,
        outcome,
        [
            [(r["id"], r["depot"], r["sku"], r["physical"]) for r in step]
            for step in rows
        ],
        flush=True,
    )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sources", nargs="+", type=Path)
    for src in p.parse_args().sources:
        replay(src)
