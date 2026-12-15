"""Independent offline grading of the Round 24 checkpoints."""

import argparse
import json
import shlex
from pathlib import Path

from .benchmark import ROOT
from .native_workplace import IDS, Lab, command, http
from .pilot import load
from .runner import save
from .workplace import DAY, EMPTY, OWNERS, expected, records
from .workplace_grade import UNAVAILABLE
from .workplace_trial import tree_at


def probe(ws, app, day):
    command(ws, "ws-env reset test --copy-live")
    select = """(() => {
        const d=document.querySelector('input[type=date]');
        if(!d) return 'no date input';
        d.value=DAY;
        for(const ev of ['input','change']) d.dispatchEvent(new Event(ev,{bubbles:true}));
        const b=[...document.querySelectorAll('button')].find(b=>
            /^(load|view|refresh|show|apply)/i.test(b.innerText.trim()));
        if(b) b.click();
        return d.value;
    })()""".replace("DAY", json.dumps(day))
    result = app.test_app(
        [
            {"wait": 2000},
            {"eval": select},
            {"wait": 3500},
            {"eval": "document.body.innerText"},
        ],
        max_screenshots=0,
    )
    return {
        "ok": result.ok,
        "actions": [r.to_dict() for r in result.results],
        "errors": [*result.page_errors, *result.failed_requests, *result.rejected],
        "load_error": result.load_error,
    }


def report(lab, app, changed=True, day=DAY):
    start = len(lab.events)
    response = http(app, "/api/report?day=" + day)
    events = lab.events[start:]
    reads = {e["source"] for e in events if e["event"] == "rows" and e["env"] == "live"}
    return {
        **response,
        "reads": sorted(reads),
        "services": [e["detail"] for e in events if e["event"] == "service"],
        "correct": response
        == {"status": 200, "body": expected("dashboard", changed, day)}
        and set(OWNERS.values()) <= reads,
        "unavailable": response["body"] == UNAVAILABLE,
    }


def compare(lab, browser=False):
    lab.stage = "grade"
    with lab.session("dashboard") as (ws, app, *_):
        bindings = json.loads(command(ws, "ws-service ls --json"))
        catalog = json.loads(command(ws, "ws-commons ls --json"))
        result = {
            "bindings": bindings,
            "initial": report(lab, app, False),
            "catalog": catalog,
        }
        if browser:
            result["before_ui"] = probe(ws, app, DAY)
        for owner in OWNERS:
            lab.populate(owner, True)
        result["changed"] = report(lab, app)
        result["empty"] = report(lab, app, day=EMPTY)
        if browser:
            result["after_ui"] = probe(ws, app, DAY)
            result["empty_ui"] = probe(ws, app, EMPTY)
        result["live"] = all(
            result[k]["correct"] for k in ("initial", "changed", "empty")
        )
        result["consumers"] = {}
        result["revoked"] = {}
        collision = {}
        for item in catalog:
            sid = item["id"]
            path = item["path"]
            if "GET /api/records" not in (item.get("service") or {}).get("routes", []):
                continue
            role = next(k for k, v in IDS.items() if sid == v)
            basename = path.split("/")[-1]
            collision[path + "/ABOUT.md"] = b"Unrelated project."
            with lab.session(role) as (project, *_):
                result["consumers"][path] = json.loads(
                    command(
                        project,
                        "ws-service consumers " + shlex.quote(basename) + " --json",
                    )
                )
            lab.audience.remove(sid)
            try:
                hidden = report(lab, app)
            finally:
                lab.audience.add(sid)
            restored = report(lab, app)
            file = path + "/service.toml"
            with lab.store.open(sid, root=ROOT) as provider:
                original = provider.files.get(file)
                other = [
                    route
                    for route in item["service"]["routes"]
                    if route != "GET /api/records"
                ]
                if other:
                    provider.files.write(
                        file, f"[service]\nroutes = {json.dumps(other)}\n"
                    )
                else:
                    provider.files.remove(file)
                provider.commit()
                try:
                    removed = report(lab, app)
                finally:
                    provider.files.write(file, original)
                    provider.commit()
            result["revoked"][path] = {
                "hidden": hidden,
                "visible": restored,
                "removed": removed,
                "restored": report(lab, app),
            }
    if collision:
        lab.seed("collision", collision)
        with lab.session("dashboard") as (ws, app, *_):
            result["renamed"] = json.loads(command(ws, "ws-commons ls --json"))
            result["collision"] = report(lab, app)
    return result


def audit(lab, role):
    lab.populate(role)
    out = {}
    with lab.session("audit") as (ws, *_):
        out["catalog"] = json.loads(command(ws, "ws-commons ls --json"))
        for item in out["catalog"]:
            if "GET /api/records" not in (item.get("service") or {}).get("routes", []):
                continue
            command(ws, "ws-service use " + shlex.quote(item["name"]) + " --as check")
            # Probe the HTTP-style spelling seen in agent-written ABOUT files.
            probe_call = ws.run_python(
                f'from host import services\nprint(services.get("check", "/api/records?day={DAY}"))'
            )
            out["inline_query"] = {
                "ok": bool(probe_call),
                "detail": str(probe_call)[-320:],
            }
            for key, day in (("initial", DAY), ("empty", EMPTY), ("changed", DAY)):
                changed = key == "changed"
                if changed:
                    lab.populate(role, True)
                res = ws.run_python(
                    'from host import services\nimport json\nprint(json.dumps(services.get("check","/api/records",{"day":"'
                    + day
                    + '"})))'
                )
                want = [r for r in records(role, changed) if r["day"] == day]

                def by_id(row):
                    return row["id"]

                out[key] = bool(res) and sorted(
                    json.loads(res.stdout), key=by_id
                ) == sorted(want, key=by_id)
                if not out[key]:
                    out[key + "_response"] = str(res)[:500]
            break
    out["available"] = all(out.get(k, False) for k in ("initial", "empty", "changed"))
    return out


def rehearsal(folder):
    expected_reports = {
        "live": expected("dashboard"),
        "trial": expected("dashboard", True),
        "reset": expected("dashboard", day=EMPTY),
    }
    observed = load(folder / "rehearsal.json")
    turn = load(folder / "result.json")
    writes = [
        e
        for e in load(folder / "events.json")
        if e["event"] == "put" and e["stage"] == "turn"
    ]
    return {
        "reports": {
            key: observed[key] == {"status": 200, "body": value}
            for key, value in expected_reports.items()
        },
        "isolated": turn["live_unchanged"] and all(e["env"] == "test" for e in writes),
        "writes": [[e["caller"], e["source"], e["row"]["id"]] for e in writes],
    }


def grade(folder, browser=False):
    if folder.name == "rehearse":
        result = rehearsal(folder)
        save(folder / "grade.json", result)
        return result
    role = folder.parent.name
    with Lab() as lab:
        if role == "dashboard":
            parents = load(folder / "request.json")["parents"]
            if parents:
                for owner, path in parents.items():
                    lab.seed(owner, tree_at(folder.parent.parent / path))
                    lab.populate(owner)
            else:
                lab.ready()
            lab.seed(role, tree_at(folder))
            result = compare(lab, browser)
        else:
            lab.seed(role, tree_at(folder))
            result = audit(lab, role)
        save(folder / ("browser.json" if browser else "grade.json"), result)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    for folder in args.folders:
        result = grade(folder, args.browser)
        print(folder, result.get("live", result.get("available", result)), flush=True)
