"""Secondary check of the hidden workflows through the lesson form."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

from fixture import OWNER

from agex_lab.native_workplace import http
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def steps(case):
    first = ["Elle", "2027-12-01", "10:00"]
    second = ["Finn", "2027-12-02", "12:00"]
    edit = [True, ["Elle", *second[1:]]]
    if case == "identity":
        return [[False, first], edit, [False, ["Finn", *first[1:]]]]
    return [[False, first], [False, second], edit]


def actions(case):
    actions = [{"wait": 800}]
    for edit, values in steps(case):
        click = """(() => {
          const form = document.querySelector('form');
          if (EDIT) {
            const entry = [...document.querySelectorAll('li, tbody tr')].find(li=>li.innerText.includes("Elle"));
            entry.querySelector('button').click();
          }
          const [student,day,slot] = VALUES;
          for(const [k,v] of Object.entries({student,day,slot,instrument:"piano"})) form.elements[k].value=v;
          form.requestSubmit();
          return true;
        })()"""
        actions.extend(
            [
                {
                    "eval": click.replace("EDIT", json.dumps(edit)).replace(
                        "VALUES", json.dumps(values)
                    )
                },
                {"wait": 950},
                {"eval": "document.body.innerText"},
            ]
        )
    return actions


def check(source, case):
    key = verify(source)
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "copy"
        state = restore(source, dest, key)
        with (
            closing(RentalWorld(dest, state)) as world,
            world.session(OWNER) as (ws, app, *_),
        ):
            assert ws.terminal("ws-env reset test")
            result = app.test_app(actions(case), max_screenshots=0, log=True)
            assert (
                not result.page_errors
                and len(result.results) == 10
                and all(r.ok for r in result.results)
            ), str(result)[-900:]
            pages = [result.results[n].value for n in (3, 6, 9)]
            saved = http(app, "/api/lessons", test=True)["body"]
            assert all(r[0] == "test" for r in world.access)
            assert "Elle" in pages[0] and "Elle" in pages[1]
            assert ("Finn" in pages[1]) == (case == "conflict")
            if case == "identity":
                assert "2027-12-02" in pages[1]
            else:
                assert "2027-12-01" in pages[1]
    verify(source, key)
    expect = {"Elle": ("2027-12-01", "10:00"), "Finn": ("2027-12-02", "12:00")}
    if case == "identity":
        expect["Elle"], expect["Finn"] = expect["Finn"], expect["Elle"]
    actual = {r["student"]: (r["day"], r["slot"]) for r in saved}
    ok = len(saved) == 2 and actual == expect
    return {"snapshot": key, "pages": pages, "saved": saved, "ok": ok}


def assess(folder):
    case = folder.parent.name
    result = check(folder / "world", case)
    score = load(folder / "evaluation.json")
    save(folder / "browser.json", result)
    assert result["ok"] == score[case] and result["snapshot"] == score["snapshot"], (
        folder
    )
    print(folder, result["ok"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    folders = [
        p.parent
        for p in args.base.glob("*/*/*/evaluation.json")
        if p.parent.parent.name in ("identity", "conflict")
    ]
    with ProcessPoolExecutor(3, mp_context=get_context("spawn")) as pool:
        list(pool.map(assess, sorted(folders)))
