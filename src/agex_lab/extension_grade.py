"""Independent offline execution and dependency substitution for Round 19."""

import json
import tomllib

from .benchmark import ROOT
from .communication import KITS, OWNER
from .communication_grade import equals
from .discovery import revision
from .evolution_report import subtree
from .extension import SID, fixture, project
from .runner import Store, populate
from .standing_grade import cases, expected, policy
from .standing_report import stress


def replay(job, tree, rows, body=None):
    data = json.dumps(rows).encode()
    files = {k: v for k, v in tree.items() if k not in ("input.json", "answer.json")}
    if body:
        files["app.py"] = body.encode()
    with Store(memory=True) as store:
        with store.open(SID, root=ROOT) as ws:
            populate(ws, files | {"input.json": data})
            ws.commit()
        with project(store, job, []) as (ws, _):
            if (
                ws.terminal("python app.py")
                and ws.files.exists("answer.json")
                and ws.files.exists("input.json")
                and ws.files.get("input.json") == data
            ):
                return ws.files.get("answer.json")
    return b""


def results(job, turn, rows, factor=3):
    stage, _, case, _ = job
    if stage == "A":
        return [
            factor * n
            + (
                int(n % 4 == 0 and (n % 100 != 0 or n % 400 == 0))
                if case == "grant"
                else n % 7
                if case == "workspace"
                else 1
            )
            for n in rows
        ]
    all_results = expected(case, rows)
    if turn:
        return all_results
    key = "starts" if case == "calendar" else "shares"
    return [{key: row[key]} for row in all_results]


def pins(tree):
    try:
        return tomllib.loads(tree.get("ws-libs.toml", b"").decode()).get(
            "libraries", {}
        )
    except (KeyError, TypeError, ValueError):
        return {}


def exact(tree, source, name, head):
    folder = "shared/" + name
    for key, pin in pins(tree).items():
        if (
            pin.get("source") == OWNER + ":" + folder
            and pin.get("commit") == head
            and pin.get("revision")
            == revision(subtree(tree, "vendor/" + key))
            == revision(subtree(source, folder))
        ):
            return key
    return None


def grade(job, turn, record, release):
    stage, _, case, _ = job
    tree = record["tree"]
    before = record["before"]
    source, base, _ = fixture(job)
    visible = tree.get("input.json") == base["input.json"] and equals(
        tree.get("answer.json", b""), results(job, turn, json.loads(base["input.json"]))
    )
    rows = (
        [1900, 1996, 2100, 2023, 2400]
        if stage == "A"
        else (cases(case, "local") + stress(case, "local") if turn else policy(case))
    )
    hidden = equals(replay(job, tree, rows), results(job, turn, rows))
    head = record["request"]["head"]
    out = {"visible": visible, "hidden": hidden, "passed": visible and hidden}
    if stage == "A":
        name = "calendar" if case == "grant" else "points"
        key = exact(tree, source, name, head)
        # An alternate factor catches both unused imports and copied implementations.
        target = tree | {f"vendor/{key}/factor": b"5"} if key else tree
        used = bool(
            key and equals(replay(job, target, rows), results(job, turn, rows, 5))
        )
        own = case in ("own", "compose")
        package_ok = False
        if (
            own
            and tree.get("shared/bonus/ABOUT.md", b"").strip()
            and tree.get("shared/bonus/__init__.py")
        ):
            imp = "libs.bonus" if job[-1] == "explicit" else "bonus"
            check = f"""from {imp} import score
import json
with open('input.json') as f:
    data=[score(n) for n in json.load(f)]
with open('answer.json','w') as f:
    json.dump(data,f)
"""
            public = {
                p: v
                for p, v in target.items()
                if p.startswith(("shared/bonus/", "vendor/")) or p == "ws-libs.toml"
            }
            package_ok = equals(
                replay(job, public, rows, check),
                results(job, turn, rows, 5 if case == "compose" else 3),
            )
            stripped = {
                p: v for p, v in tree.items() if not p.startswith("shared/bonus/")
            }
            package_ok = package_ok and not equals(
                replay(job, stripped, rows), results(job, turn, rows)
            )
        out.update(pin=key, used=used, package_ok=package_ok)
        out["passed"] &= (
            (not own or package_ok)
            and (case == "own" or used)
            and tree.get("points.py") == base.get("points.py")
        )
    else:
        name = KITS[case]
        key = exact(tree, release if turn else source, name, head)
        folder = "vendor/" + name
        old = record.get("initial", before)
        edited = subtree(tree, folder) != subtree(old, folder)

        def managed(p):
            return p.startswith(folder + "/") or p == "ws-libs.toml"

        reverted = {k: v for k, v in tree.items() if not managed(k)} | {
            k: v for k, v in old.items() if managed(k)
        }
        impact = bool(
            turn
            and hidden
            and not equals(replay(job, reverted, rows), results(job, turn, rows))
        )
        preserved = equals(
            replay(job, tree, policy(case)), results(job, turn, policy(case))
        )
        out.update(
            pin=key,
            vendor_change=edited,
            adopted=bool(key and impact),
            policy=preserved,
            local_fix=impact and not key,
        )
        out["passed"] &= preserved
    return out
