"""Replay each observed Round 25 contract independently of agent claims."""

import argparse
import json
import shlex
from pathlib import Path

from .native_workplace import Lab, command
from .round24_grade import grade
from .runner import save
from .workplace import DAY, EMPTY, OWNERS, records
from .workplace_trial import tree_at


def check_rows(ws, paths, role, day, changed):
    rows = []
    for path in paths:
        params = {"date" if path in ("/api/stock", "/api/pickups") else "day": day}
        response = ws.run_python(
            "from host import services\nimport json\n"
            f"print(json.dumps(services.get('check',{path!r},{params!r})))"
        )
        if not response:
            return False
        data = json.loads(response.stdout)
        if not isinstance(data, list):
            return False
        for r in data:
            if path in ("/api/stock", "/api/pickups"):
                row = {
                    "day": r["date"],
                    "site": r["site"],
                    "id": r["id"],
                    "kind": "stock" if path == "/api/stock" else "pickup",
                    "units": r["quantity"],
                }
                if path == "/api/pickups":
                    row["minute"] = r["minute"]
                rows.append(row)
            else:
                rows.append(r)
    want = [r for r in records(role, changed) if r["day"] == day]

    def key(row):
        return row["id"]

    return sorted(rows, key=key) == sorted(want, key=key)


def owner_check(folder):
    role = folder.parent.name
    with Lab() as lab:
        lab.seed(role, tree_at(folder))
        with lab.session("audit") as (ws, *_):
            catalog = json.loads(command(ws, "ws-commons ls --json"))
            result = {"catalog": catalog, "available": False}
            for row in catalog:
                info = row.get("service") or {}
                routes = info.get("routes", [])
                if not routes or info.get("errors"):
                    continue
                command(
                    ws, "ws-service use " + shlex.quote(row["name"]) + " --as check"
                )
                if "GET /api/records" in routes:
                    paths = ["/api/records"]
                elif role == "staffing" and "GET /api/shifts" in routes:
                    paths = ["/api/shifts"]
                elif role == "inventory" and {
                    "GET /api/stock",
                    "GET /api/pickups",
                } <= set(routes):
                    paths = ["/api/stock", "/api/pickups"]
                else:
                    raise ValueError(routes)
                result.update(
                    routes=routes, read_only=all(r.startswith("GET ") for r in routes)
                )
                for case, day, changed in (
                    ("initial", DAY, False),
                    ("changed", DAY, True),
                    ("empty", EMPTY, True),
                ):
                    lab.populate(role, changed)
                    result[case] = check_rows(ws, paths, role, day, changed)
                result["available"] = all(
                    result[k] for k in ("initial", "changed", "empty")
                )
                break
    save(folder / "audit25.json", result)
    return result


def check(folder, browser):
    if folder.parent.name in OWNERS:
        result = owner_check(folder)
        print(folder, result["available"], result.get("routes"), flush=True)
    else:
        result = grade(folder, browser)
        print(
            folder,
            result["live"],
            [result[k]["unavailable"] for k in ("initial", "changed", "empty")],
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    for folder in args.folders:
        check(folder, args.browser)
