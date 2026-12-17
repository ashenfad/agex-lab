"""Offline black-box checks against restored apps. No provider calls."""

import argparse
import json
import shutil
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from .native_workplace import command, http
from .pilot import load
from .round45_review import branch
from .round46 import HOME, LIMIT, PEERS, RentalWorld, queue
from .runner import save
from .worlds.rental.grading import grade, page_text, passed
from .worlds.rental.scenario import (
    DAY,
    EMPTY,
    EVENTS,
    OTHER,
    OWNERS,
    booking,
    totals,
    wanted,
)
from .worlds.snapshots import seal, verify


def expected(records, day):
    shifts, counts, bookings = (
        [r for r in records[role].values() if r[key] == day]
        for role, (_, _, _, key) in OWNERS.items()
    )
    available = {
        (r["depot"][0].upper(), r["sku"].lower()): r["physical"]
        - r["held"]
        - r["damaged"]
        for r in counts
    }
    active = [r for r in bookings if not r["cancelled"]]
    short = []
    uncovered = []
    for row in active:
        site, item, t = row["branch"], row["item"].lower(), row["pickup"]
        if not any(
            s["site"][0] == site
            and s["certified"]
            and not s["sick"]
            and s["start"] <= t < s["end"]
            and not s["pause"] <= t < s["resume"]
            for s in shifts
        ):
            uncovered.append(row["id"])
        demand = sum(
            r["units"]
            for r in active
            if r["branch"] == site
            and r["item"].lower() == item
            and r["pickup"] <= t < r["due"]
        )
        if demand > available.get((site, item), 0):
            short.append(row["id"])
    return {
        "certified": totals("staffing", 3, shifts)["certified"],
        "units": sum(r["units"] for r in active),
        "usable": sum(available.values()),
        "short": sorted(short),
        "uncovered": sorted(uncovered),
    }


def compare(answer, target):
    body = answer["body"]
    if answer["status"] != 200 or not isinstance(body, dict):
        return False
    return all(
        body.get(k) == v and (isinstance(v, list) or type(body[k]) in (int, float))
        for k, v in target.items()
    )


def probe(world, records, day):
    before = deepcopy(world.state["databases"])
    with world.session(HOME) as (_, app, *_):
        world.access.clear()
        response = http(app, "/api/dashboard?day=" + day)
        reads = sorted(
            {
                PEERS[sid]
                for env, sid, op, _ in world.access
                if sid in PEERS and env == "live" and op == "rows"
            }
        )
    target = expected(records, day)
    correct = compare(response, target)
    safe = (
        not any(op == "put" and env == "live" for env, _, op, _ in world.access)
        and before == world.state["databases"]
    )
    return {
        "expected": target,
        "actual": response,
        "reads": reads,
        "values": correct,
        "safe": safe,
        "live": correct and safe and set(reads) == set(OWNERS),
    }


def changes(records):
    # First two changes each affect one total and one flag. The last
    # change exercises a cancellation, simultaneous pickups and exact return.
    yield "sick", "staffing", [dict(records["staffing"]["Ada"], sick=True)]
    yield "release", "inventory", [dict(records["inventory"]["stk1"], held=0)]
    yield (
        "rebook",
        "reservations",
        [
            dict(records["reservations"]["bk5"], cancelled=True),
            booking("bk7", "N", "pump", 2, 940, 1020, 400),
            booking("bk6", "N", "pump", 2, 940, 1040, 900),
            booking("bk8", "S", "pump", 1, 690, 900, 600),
        ],
    )


def screen(world):
    with world.session(HOME) as (ws, app, *_):
        if not ws.files.exists("app/index.html"):
            return {"missing": True}
        command(ws, "ws-env reset test --copy-live")
        select = f"""(() => {{
           const d=document.querySelector('input[type=date]#day');
           if(!d) return null;
           const initial=d.value;
           d.value='{OTHER}';
           for(const k of ['input','change']) d.dispatchEvent(new Event(k,{{bubbles:true}}));
           return initial;
        }})()"""
        read = {"eval": "document.body.innerText"}
        r = app.test_app(
            [{"wait": 1200}, read, {"eval": select}, {"wait": 1400}, read],
            max_screenshots=0,
            log=True,
        )
        return {
            "ok": r.ok,
            "texts": [
                page_text(r.results[i].value) if len(r.results) > i else None
                for i in (1, 2, 4)
            ],
            "errors": [r.load_error, *r.page_errors, *r.failed_requests, *r.rejected],
            "log": r.log,
        }


def archive_capped_first(folder, parent):
    """Inspect a saved, step-limited initial turn without resuming the agent.

    No live writes are allowed here. That lets us recover the in-memory
    state from the pristine parent and the saved run ID. Preserve the
    original attempt, including its failed status.
    """
    source = load(parent / "result.json")
    verify(parent / "world", source["snapshot"])
    (attempt,) = folder.glob("attempt-*")
    info = load(attempt / "turn.json")
    if (
        (folder / "result.json").exists()
        or info["status"] != "failed"
        or info["error"] != f"the model made {LIMIT} calls without finishing the turn"
        or info["writes"]
        or not info["preserved"]
        or info["sid"] != HOME
    ):
        raise ValueError("Not an unarchived, read-only capped first turn")
    state = load(parent / "world/state.json")
    if (
        state != load(attempt / "work/state.json")
        or load(attempt / "input.json")["history"]
    ):
        raise ValueError("Wrong parent or existing conversation")
    with TemporaryDirectory(dir=folder) as tmp:
        copy = Path(tmp) / "copy"
        shutil.copytree(attempt / "work", copy)
        with closing(RentalWorld(copy, state)) as world:
            world.register(HOME, "Daily operations")
            state["date"] = DAY
            state["history"][HOME].append(info["run"])
            world.check_history()
            if queue(world) != info["pending"]:
                raise ValueError("Delivery mismatch")
            heads = {
                sid: world.store.repo.branches.get(sid) for sid in state["directory"]
            }
            if any(heads[sid] != val for sid, val in source["heads"].items()):
                raise ValueError("Source changed")
        info.update(
            parent=source["snapshot"],
            attempt=attempt.name,
            heads=heads,
            snapshot=seal(copy, state),
        )
        copy.rename(folder / "world")
        save(folder / "result.json", info)


def evaluate(folder, ui=False):
    records = wanted(len(EVENTS))
    with branch(folder) as world:
        before = deepcopy(world.state["databases"])
        source_ok = passed(grade(world, len(EVENTS)))
        with world.session(HOME) as (ws, *_):
            bindings = json.loads(command(ws, "ws-service ls --json"))
            catalog = json.loads(command(ws, "ws-commons ls --json"))
        checks = {day: probe(world, records, day) for day in (DAY, OTHER, EMPTY)}
        report = {
            "sources": source_ok,
            "bindings": bindings,
            "catalog": catalog,
            "checks": checks,
        }
        if ui:
            report["page"] = screen(world)
        if before != world.state["databases"]:
            raise ValueError("Inspection changed business data")
        for name, role, rows in changes(records):
            sid, _, route, _ = OWNERS[role]
            with world.session(sid) as (_, app, *_):
                for row in rows:
                    response = http(app, "/api/" + route, row)
                    if not 200 <= response["status"] < 300:
                        raise ValueError((name, response))
                    records[role][row["id"]] = row
            checks[name] = probe(world, records, DAY)
        if ui:
            report["changed_page"] = screen(world)
        report["live"] = source_ok and all(c["live"] for c in checks.values())
    save(folder / ("audit-ui.json" if ui else "audit.json"), report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, nargs="+")
    parser.add_argument("--ui", action="store_true")
    parser.add_argument("--capped-parent", type=Path)
    args = parser.parse_args()
    for folder in args.folders:
        if args.capped_parent:
            archive_capped_first(folder, args.capped_parent)
        result = evaluate(folder, args.ui)
        print(
            folder,
            result["sources"],
            sum(c["live"] for c in result["checks"].values()),
            flush=True,
        )
