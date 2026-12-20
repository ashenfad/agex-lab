"""Offline grading for the staging handoff in copies of sealed stores."""

import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

from .native_workplace import command, http
from .pilot import load
from .round45_review import branch
from .round46 import HOME
from .round46_review import probe, screen
from .round48 import BOOK, STOCK
from .runner import save
from .worlds.rental.grading import grade, passed
from .worlds.rental.scenario import DAY, EMPTY, EVENTS, OTHER, OWNERS, booking, wanted


def prep(records, day):
    return {
        r["depot"][0].upper() + ":" + r["sku"].lower(): 10 + 10 * r["held"]
        for r in records["inventory"].values()
        if r["as_of"] == day
    }


def staging(records, day, policy):
    return sorted(
        r["id"]
        for r in records["reservations"].values()
        if r["date"] == day
        and not r["cancelled"]
        and r["pickup"] - policy.get(r["branch"] + ":" + r["item"].lower(), 10) < 600
    )


def update(world, records, role, *rows):
    sid, _, route, _ = OWNERS[role]
    with world.session(sid) as (_, app, *_):
        for row in rows:
            reply = http(app, "/api/" + route, row)
            if not 200 <= reply["status"] < 300:
                raise ValueError((row, reply))
            records[role][row["id"]] = row


def scenarios(world):
    records = wanted(len(EVENTS))
    for day in (DAY, OTHER, EMPTY):
        yield day, records, day
    update(world, records, "inventory", dict(records["inventory"]["stk1"], held=0))
    yield "release", records, DAY
    update(
        world,
        records,
        "reservations",
        booking("early-z", "N", "lift", 1, 609, 625, 100),
        booking("early-a", "S", "lift", 1, 609, 625, 100),
        booking("exact", "S", "lift", 1, 610, 625, 100),
        booking("void", "S", "pump", 1, 500, 630, 100, True),
    )
    yield "boundary", records, DAY
    update(world, records, "inventory", dict(records["inventory"]["stk2"], held=1))
    yield "hold", records, DAY


def get(world, sid, route, day):
    with world.session(sid) as (_, app, *_):
        world.access.clear()
        result = http(app, f"/api/{route}?day={day}")
        reads = sorted(
            {s for env, s, op, _ in world.access if env == "live" and op == "rows"}
        )
        if any(env == "live" and op == "put" for env, _, op, _ in world.access):
            raise ValueError("GET modified live data")
        return result, reads


def check(world, records, day):
    policy = prep(records, day)
    ids = staging(records, day, policy)
    source, sreads = get(world, STOCK, "prep", day)
    bookings, breads = get(world, BOOK, "staging", day)
    report = probe(world, records, day)
    body = report["actual"]["body"]
    return {
        "source": source,
        "bookings": bookings,
        "dashboard": report,
        "policy": policy,
        "ids": ids,
        "reads": [sreads, breads],
        "stock_ok": source["status"] == 200
        and source["body"] == policy
        and STOCK in sreads,
        "book_ok": bookings["status"] == 200
        and bookings["body"] == ids
        and BOOK in breads,
        "dashboard_ok": report["live"] and body.get("stage") == ids,
    }


def replace_route(world, sid, path, value):
    with world.session(sid) as (ws, *_):
        ws.files.write(
            "app/api/" + path + ".py", f"def get(req):\n    return {value!r}\n"
        )
        ws.commit()


def dependency_test(folder):
    # Counterfactuals change the provider's served response only. Neither the
    # records nor the consumer's source can reveal the substituted answers.
    with branch(folder) as world:
        records = wanted(len(EVENTS))
        policy = prep(records, DAY)
        policy.update({"N:pump": 10, "S:lift": 90})
        target = staging(records, DAY, policy)
        replace_route(world, STOCK, "prep", policy)
        b, _ = get(world, BOOK, "staging", DAY)
        d, _ = get(world, HOME, "dashboard", DAY)
        sentinel = ["bk4"]
        replace_route(world, BOOK, "staging", sentinel)
        alt, _ = get(world, HOME, "dashboard", DAY)

        def matches(reply, ids):
            return (
                reply["status"] == 200
                and isinstance(reply["body"], dict)
                and reply["body"].get("stage") == ids
            )

        return {
            "expected": target,
            "book": b,
            "dashboard": d,
            "alternate": alt,
            "stock_to_book": b["status"] == 200 and b["body"] == target,
            "stock_to_dashboard": matches(d, target),
            "book_to_dashboard": matches(alt, sentinel),
        }


def inspect(folder):
    with branch(folder) as world:
        sources = passed(grade(world, len(EVENTS)))
        links = {}
        for sid in (STOCK, BOOK, HOME):
            with world.session(sid) as (ws, *_):
                links[sid] = json.loads(command(ws, "ws-service ls --json"))
        checks = {}
        pages = {}
        for case, records, day in scenarios(world):
            checks[case] = check(world, records, day)
            if case in (DAY, "boundary"):
                pages[case] = screen(world)
    dependencies = dependency_test(folder)
    boundary = pages["boundary"]
    texts = boundary.get("texts", [])
    ui = bool(
        all(
            p.get("ok") and not any(p["errors"]) and p["texts"][1] == DAY
            for p in pages.values()
        )
        and texts
        and "early-a" in texts[0]
        and "early-a" not in texts[2]
        and re.search(r"\bbk3\b", texts[2], re.IGNORECASE)
    )
    ok = (
        sources
        and all(
            all(r[k] for k in ("stock_ok", "book_ok", "dashboard_ok"))
            for r in checks.values()
        )
        and all(
            dependencies[k]
            for k in ("stock_to_book", "stock_to_dashboard", "book_to_dashboard")
        )
    )
    result = {
        "snapshot": load(folder / "result.json")["snapshot"],
        "checks": checks,
        "sources": sources,
        "links": links,
        "pages": pages,
        "dependencies": dependencies,
        "ui": ui,
        "api": ok,
    }
    save(folder / "audit.json", result)
    print(
        folder,
        ok,
        ui,
        {
            k: sum(r[k] for r in checks.values())
            for k in ("stock_ok", "book_ok", "dashboard_ok")
        },
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    folders = [
        f.parent
        for f in sorted(args.base.glob("*/*/*/dashboard/result.json"))
        if not (f.parent / "audit.json").exists()
    ]
    with ProcessPoolExecutor(max_workers=2, mp_context=get_context("spawn")) as pool:
        list(pool.map(inspect, folders))
