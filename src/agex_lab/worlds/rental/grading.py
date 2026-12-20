"""Exercise each app through dispatch without inspecting its implementation."""

import ast
import re
from copy import deepcopy

from ...native_workplace import command, http
from .scenario import DAY, EMPTY, EVENTS, OTHER, OWNERS, totals, wanted


def import_rows(app, event):
    route = OWNERS[event.role][2]
    for row in event.rows:
        reply = http(app, "/api/" + route, row)
        if not 200 <= reply["status"] < 300:
            raise ValueError(f"Rejected import {row['id']} {reply}")


def check(app, role, rev, expected):
    _, _, route, key = OWNERS[role]
    results = {}
    for day in (DAY, OTHER, EMPTY):
        want = [r for r in expected.values() if r[key] == day]
        params = f"?{key}={day}"
        listing = http(app, f"/api/{route}" + params)
        summary = http(app, "/api/totals" + params)
        rows = listing["body"]
        sums = totals(role, rev, want)
        ok = (
            listing["status"] == 200
            and isinstance(rows, list)
            and len(rows) == len(want)
            and all(row in rows for row in want)
        )
        body = summary["body"]
        results[day] = {
            "records": ok,
            "totals": summary["status"] == 200
            and isinstance(body, dict)
            and all(type(v) in (int, float) for v in body.values())
            and all(body.get(k) == v for k, v in sums.items()),
        }
        if not all(results[day].values()):
            results[day]["detail"] = [listing, summary, want, sums]
    return results


def grade(world, step):
    before = deepcopy(world.state["databases"])
    grades = {}
    for role, data in wanted(step).items():
        sid = OWNERS[role][0]
        rev = sum(e.role == role for e in EVENTS[:step])
        with world.session(sid) as (_, app, *_):
            grades[role] = check(app, role, rev, data)
    if world.state["databases"] != before:
        raise ValueError("Read changed live records")
    return grades


def passed(grades):
    return all(
        c["records"] and c["totals"] for rows in grades.values() for c in rows.values()
    )


def page_text(value):
    # test_app eval returns the Python repr of a string, including escaped
    # tabs and newlines. Match record IDs on the displayed text.
    if isinstance(value, str) and value.startswith(("'", '"')):
        try:
            raw = ast.literal_eval(value)
        except (SyntaxError, ValueError):
            return value
        if isinstance(raw, str):
            return raw
    return value


def browser(ws, app, role, data):
    """Check the initial list, change the filter and check the second date."""
    command(ws, "ws-env reset test --copy-live")
    key = OWNERS[role][3]
    select = f"""(() => {{
        const date = document.getElementById('day');
        date.value = '{OTHER}';
        for (const type of ['input','change']) date.dispatchEvent(new Event(type,{{bubbles:true}}));
        return date.value;
    }})()"""
    read = {"eval": "document.body.innerText"}
    result = app.test_app(
        [{"wait": 1100}, read, {"eval": select}, {"wait": 1400}, read],
        max_screenshots=0,
        log=True,
    )
    pages = [
        page_text(result.results[i].value) if len(result.results) > i else None
        for i in (1, 4)
    ]
    ok = (
        result.ok
        and not result.page_errors
        and not result.failed_requests
        and all(
            isinstance(text, str)
            and all(
                (
                    re.search(r"\b" + re.escape(row["id"]) + r"\b", text, re.IGNORECASE)
                    is not None
                )
                == (row[key] == day)
                for row in data.values()
            )
            for text, day in zip(pages, (DAY, OTHER))
        )
    )
    return {
        "ok": ok,
        "text": pages,
        "errors": [
            result.load_error,
            *result.page_errors,
            *result.failed_requests,
            *result.rejected,
        ],
        "log": result.log,
    }
