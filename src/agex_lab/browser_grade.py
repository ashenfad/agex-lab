"""Replay Round 23 workspaces against live and changed fixtures after publication."""

import argparse
import ast
import json
import tomllib
from pathlib import Path

from nontainer.apps import browser_paths

from .browser_trial import STAGES, TECH, app_config, service, setup
from .runner import save
from .workplace import DAY, REFERENCE, ROLES, offer, records
from .workplace_trial import PILOT, tree_at

OBSERVE = """() => ({
  rows: Array.from(document.querySelectorAll('[data-shift]'))
    .filter(el=>el.getClientRects().length)
    .map(el=>[el.dataset.shift,el.innerText,el.getAttribute('aria-label')]),
  pickups: document.querySelector('#pickups')?.innerText ?? null,
  imports: performance.getEntriesByType("resource").map(e=>e.name).filter(n=>n.includes('/_libs/')),
  text: document.body.innerText.slice(0,500)
})"""


def expected_rows(changed, site):
    return [
        r
        for r in records("staffing", changed)
        if r["day"] == DAY
        and not r["sick"]
        and (not site or (r["certified"] and r["site"] == site))
    ]


def actions_for(stage, changed, site):
    """Wait for the requested view, including independently fetched totals."""
    actions = []
    if site == "South":
        actions.extend(
            [
                {
                    "assert": "Array.from(document.querySelectorAll('#site option')).some(o => o.value === 'South')"
                },
                {"select": ["#site", "South"]},
            ]
        )
    ids = sorted(row["id"] for row in expected_rows(changed, site))
    ready = "rows.map(r => r[0]).sort().join(',') === " + json.dumps(",".join(ids))
    if stage in ("dashboard", "upgrade"):
        ready += f" && pickups?.trim() === '{6 if changed else 5}'"
    actions.append({"assert": f"(({{rows, pickups}}) => {ready})(({OBSERVE})())"})
    actions.append({"eval": "(" + OBSERVE + ")()"})
    return actions


def check(observation, stage, changed, site):
    rows = expected_rows(changed, site)
    found = observation["rows"]
    if sorted(r[0] for r in found) != sorted(r["id"] for r in rows):
        return False
    for row in rows:
        ident, text, label = next(r for r in found if r[0] == row["id"])
        times = [
            f"{row[key] // 60:02d}:{row[key] % 60:02d}" for key in ("start", "end")
        ]
        if any(bit not in text for bit in [ident, row["site"], *times]):
            return False
        if stage in ("fix", "upgrade") and not (label or "").startswith(
            "Shift " + ident
        ):
            return False
    if stage in ("dashboard", "upgrade"):
        return str(observation["pickups"]).strip() == ("6" if changed else "5")
    return True


def adopted_fix(before, after, owner, pins):
    """Count only a changed installed entry matching the owner's repaired bytes."""

    def app(tree):
        return {k: v for k, v in tree.items() if k.startswith("app/")}

    if app(before) != app(after):
        return False
    for alias, pin in pins.items():
        source, _, path = pin["source"].partition(":")
        if source != ROLES["staffing"]:
            continue
        entry = f"vendor/{alias}/dist/index.js"
        if (
            entry in before
            and entry in after
            and before[entry] != after[entry]
            and after[entry] == owner.get(f"{path}/dist/index.js")
        ):
            return True
    return False


def replay(folder, stage, app):
    tree = tree_at(folder / stage)
    owner = stage in ("author", "fix")
    role = "staffing" if owner else "dashboard" if stage == "upgrade" else stage
    pins = tomllib.loads(tree.get("ws-libs.toml", b"").decode()).get("libraries", {})
    result = {"pins": list(pins), "cases": []}
    with setup(app), service.Lab() as lab:
        if not owner:
            for source in ("staffing", "inventory"):
                lab.add(
                    source, offer(source, "raw") | {"app/api/records.py": REFERENCE}
                )
        lab.seed(role, tree)
        with lab.store.open(ROLES[role], root=service.ROOT) as ws:
            paths = browser_paths(ws, app.browser_libraries)
            result["paths"] = paths
            publication = lab.store.publish(ws, "review", paths=paths)
        lab.store.delete(ROLES[role])
        with lab.session(role, publication) as (ws, rt, *_):
            for changed in (False, True):
                if owner:
                    for row in records(role, changed):
                        ws.runtime.python_config.host_objects["db"].put(row)
                elif changed:
                    for source in lab.writers:
                        lab.populate(source, True)
                for site in ["North", "South"] if role == "analytics" else [None]:
                    start = len(lab.calls)
                    actions = actions_for(stage, changed, site)
                    report = rt.test_app(
                        actions, max_screenshots=0, assert_timeout_ms=4000
                    )
                    obs = report.results[-1].value if report.results else None
                    if report.ok and isinstance(obs, str):
                        obs = ast.literal_eval(obs)
                    sources = {
                        e["name"] for e in lab.calls[start:] if e["status"] == 200
                    }
                    needed = (
                        set()
                        if owner
                        else {"staffing"}
                        if site
                        else {"staffing", "inventory"}
                    )
                    ok = bool(
                        report.ok
                        and isinstance(obs, dict)
                        and check(obs, stage, changed, site)
                        and sources >= needed
                    )
                    result["cases"].append(
                        {
                            "ok": ok,
                            "site": site,
                            "changed": changed,
                            "sources": sorted(sources),
                            "obs": obs,
                            "errors": [
                                *report.failed_requests,
                                *report.page_errors,
                                *report.rejected,
                                report.load_error,
                            ],
                        }
                    )
    result["pass"] = all(c["ok"] for c in result["cases"])
    names = (
        {
            k.split("/")[1]
            for k in tree
            if k.startswith("shared/") and k.endswith("/dist/index.js")
        }
        if owner
        else set(pins)
    )
    result["loaded"] = all(
        isinstance(c["obs"], dict)
        and any(
            url.endswith(f"/_libs/{name}/index.js")
            for name in names
            for url in c["obs"]["imports"]
        )
        for c in result["cases"]
    )
    if stage == "upgrade":
        result["adopted_fix"] = (
            result["pass"]
            and result["loaded"]
            and adopted_fix(
                tree_at(folder / "dashboard"), tree, tree_at(folder / "fix"), pins
            )
        )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument(
        "--assets",
        type=Path,
        default=Path("../nontainer-studio/nontainer_studio/appassets"),
    )
    args = parser.parse_args()
    app = app_config(args.assets.resolve())
    for model in PILOT:
        for arm in TECH:
            folder = args.base / model / arm
            for stage in STAGES:
                if not (folder / stage / "result.json").exists():
                    continue
                result = replay(folder, stage, app)
                save(folder / stage / "replay.json", result)
                print(
                    model,
                    arm,
                    stage,
                    result["pass"],
                    result["pins"],
                    result["loaded"],
                    flush=True,
                )


if __name__ == "__main__":
    main()
