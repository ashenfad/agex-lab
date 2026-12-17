"""Post-hoc browser smoke test specific to the six generated UIs, outside the grading rubric."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from .native_workplace import command, http
from .round45_review import branch
from .runner import save
from .worlds.rental.scenario import DAY, OWNERS, booking, shift, stock

NAME = "probe77"
CASES = {
    "staffing": (shift(NAME, "North", 480, 1020, 720, 750, True), {"end": 1080}),
    "inventory": (stock(NAME, "north-01", "LIFT", 13, 1, 1), {"physical": 15}),
    "reservations": (booking(NAME, "N", "pump", 1, 540, 660, 2500), {"due": 780}),
}

SUBMIT = """(values => {
 const inline = document.querySelector('#edit-physical');
 if (inline) {
    inline.value=values.physical;
    inline.dispatchEvent(new Event('input',{bubbles:true}));
    [...inline.closest('tr').querySelectorAll('button')].find(el=>/save/i.test(el.innerText)).click();
    return true;
 }
 const form = document.querySelector('form');
 const inputs = [...form.querySelectorAll('input,select')];
 for(const [key,value] of Object.entries(values)) {
   const field = inputs.find(el => [el.id,el.name].some(n => n===key || n.endsWith('-'+key)));
   if (!field && (value === '2027-04-05' || key==='id')) continue;
   if (!field) throw Error('unknown field '+key);
   if(field.type==='checkbox') field.checked=value;
   else field.value=value;
   for(const type of ['input','change']) field.dispatchEvent(new Event(type,{bubbles:true}));
 }
 if(!form.checkValidity()) throw Error('invalid form');
 form.requestSubmit();
 return true;
})"""
EDIT = """(() => {
 const row=[...document.querySelectorAll('tr')].find(el=>el.innerText.toLowerCase().includes('probe77') || (el.innerText.includes('north-01') && el.innerText.includes('LIFT')));
 const button=[...row.querySelectorAll('button')].find(el=>/edit/i.test(el.innerText));
 button.click();
 return true;
})()"""


def exercise(world, role):
    sid, _, route, key = OWNERS[role]
    row, change = CASES[role]
    with world.session(sid) as (ws, app, *_):
        command(ws, "ws-env reset test --copy-live")
        world.access.clear()
        test = app.test_app(
            [
                {"wait": 800},
                {"eval": SUBMIT + "(" + json.dumps(row) + ")"},
                {"wait": 1000},
                {"eval": EDIT},
                {"wait": 250},
                {"eval": SUBMIT + "(" + json.dumps(change) + ")"},
                {"wait": 1100},
            ],
            max_screenshots=0,
            log=True,
        )
        path = f"/api/{route}?{key}={DAY}"
        result = http(app, path, test=True)
        writes = [
            record
            for env, target, op, record in world.access
            if env == "test" and target == sid and op == "put"
        ]
        visible = result["body"]
        # The inventory form may assign an ID itself. Check the same ID after editing.
        if writes and role == "inventory":
            row = {**row, "id": writes[0]["id"]}
        ok = (
            test.ok
            and not test.page_errors
            and row in writes
            and result["status"] == 200
            and isinstance(visible, list)
            and (row | change) in visible
            and all(env != "live" or op != "put" for env, _, op, _ in world.access)
        )
        return {
            "ok": ok,
            "writes": writes,
            "errors": [*test.page_errors, *test.failed_requests, *test.rejected],
            "actions": [a.to_dict() for a in test.results],
            "log": test.log,
        }


def run(folder, roles):
    with branch(folder) as world:
        before = deepcopy(world.state["databases"])
        results = {r: exercise(world, r) for r in roles}
        if world.state["databases"] != before:
            raise ValueError("Live state changed")
    save(folder / "forms.json", results)
    print(folder, {k: v["ok"] for k, v in results.items()}, flush=True)
    return all(v["ok"] for v in results.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--role", choices=CASES)
    args = parser.parse_args()
    if not run(args.folder, [args.role] if args.role else CASES):
        raise SystemExit(1)
