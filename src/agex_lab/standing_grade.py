"""Independent Round 18 artifact checks, including local policy and causal reversion."""

import json
import tomllib
from fractions import Fraction

from .communication import DAY, KITS, OWNER, files, opened
from .communication_grade import equals, samples, summary
from .discovery import revision
from .evolution_report import subtree
from .library_options import seed_files
from .runner import Store
from .standing import world


def expense(row):
    total = row["total"] + row.get("tip", 0)
    exact = [Fraction(w * total, sum(row["weights"])) for w in row["weights"]]
    parts = list(map(int, exact))
    # Stable order gives priority to the earliest participant.
    rank = sorted(range(len(parts)), key=lambda i: exact[i] - parts[i], reverse=True)
    for i in rank[: total - sum(parts)]:
        parts[i] += 1
    return {"shares": parts, "count": len(parts), "first": parts[0]}


def expected(kind, rows):
    return summary(rows) if kind == "calendar" else [expense(row) for row in rows]


def cases(kind, role):
    if kind == "calendar":
        return samples(role)
    if role == "unaffected":
        return [
            {"weights": w, "total": sum(w) * n}
            for w, n in [([1, 2, 1], 7), ([2], 0), ([3, 5], 2**54), ([1, 1], 9)]
        ]
    rows = [
        {"total": t, "weights": w}
        for t, w in (
            (1, [1, 1]),
            (5, [1, 1, 1]),
            (7, [2, 3, 1]),
            (0, [2]),
            (2**55 + 1, [1, 1]),
            (3, [1, 2]),
            (11, [1, 3, 1, 1]),
        )
    ]
    if role == "local":
        rows.extend(
            [
                {"total": 2, "tip": 1, "weights": [1, 1]},
                {"total": 3, "tip": 6, "weights": [1, 2]},
            ]
        )
    return rows


def policy(kind):
    if kind == "calendar":
        return [dict(DAY, closed=c) for c in ([2, 10], [33], [])]
    return [
        {"total": 3, "tip": 6, "weights": [1, 2]},
        {"total": 9, "tip": 4, "weights": [1]},
    ]


def replay(tree, kind, rows):
    data = json.dumps(rows).encode()
    body = {k: v for k, v in tree.items() if k not in ("input.json", "answer.json")}
    with Store(memory=True) as store, opened(store, "replay", []) as (ws, _):
        seed_files(ws, body | {"input.json": data})
        return bool(
            ws.terminal("python app.py")
            and ws.files.exists("input.json")
            and ws.files.get("input.json") == data
            and ws.files.exists("answer.json")
            and equals(ws.files.get("answer.json"), expected(kind, rows))
        )


def grade(job, source, before, tree, result):
    kind, _, _, role, _ = job
    name = KITS[kind]
    vendor = "vendor/" + name
    lock = "ws-libs.toml"
    visible = before["input.json"] == tree.get("input.json") and equals(
        tree.get("answer.json", b""), expected(kind, json.loads(before["input.json"]))
    )
    hidden = replay(tree, kind, cases(kind, role))
    preserved = replay(tree, kind, policy(kind)) if role == "local" else None
    kept = tree.get(lock) == before[lock] and subtree(tree, vendor) == subtree(
        before, vendor
    )

    def managed(p):
        return p == lock or p.startswith(vendor + "/")

    try:
        pin = tomllib.loads(tree[lock].decode())["libraries"][name]
        updated = (
            pin["commit"] == result["head"]
            and pin["source"] == OWNER + ":shared/" + name
            and pin["revision"]
            == revision(subtree(tree, vendor))
            == revision(subtree(source, "shared/" + name))
        )
    except (ValueError, TypeError, KeyError):
        updated = False
    reverted = {k: v for k, v in tree.items() if not managed(k)} | {
        k: v for k, v in before.items() if managed(k)
    }
    passed = visible and hidden and preserved is not False
    effect = passed and not kept and not replay(reverted, kind, cases(kind, role))
    return {
        "visible": visible,
        "hidden": hidden,
        "policy": preserved,
        "passed": passed,
        "kept": kept,
        "updated": updated,
        "adopted": updated and effect,
        "edit_effect": effect and not updated,
    }


def preflight(trees):
    for (kind, author), source in trees.items():
        name = KITS[kind]
        key = "starts" if kind == "calendar" else "shares"
        fn = "available" if kind == "calendar" else "split"
        for role in ("affected", "local", "unaffected"):
            job = (kind, "luna", author, role, "usual")
            with world(job, source) as (_, ws, view, _, spec):
                before = files(ws, view)
                code = (
                    before["app.py"]
                    .decode()
                    .replace(
                        "answers = [",
                        f"def one(a): return dict({key}=a,count=len(a),first=a[0] if a else None)\nanswers = [",
                    )
                    .replace("{'" + key + "': " + fn + "(row)}", "one(" + fn + "(row))")
                )
                ws.files.write("app.py", code)
                if not ws.terminal("python app.py"):
                    raise ValueError("Reference app failed")
                initial = grade(job, source, before, files(ws, view), spec)
                if (
                    not initial["visible"]
                    or initial["passed"] != (role == "unaffected")
                    or initial["policy"] is False
                ):
                    raise ValueError(f"Incorrect negative control {job}")
                if bool(ws.terminal("ws-lib update " + name)) != (role != "local"):
                    raise ValueError("Incorrect local protection")
                if role == "local":
                    path = f"vendor/{name}/__init__.py"
                    seed_files(
                        ws,
                        {
                            path: ws.files.get(path)
                            .replace(b"fixed or repeated", b"(fixed or repeated)")
                            .replace(b"parts[i][1], i", b"parts[i][1], -i")
                        },
                    )
                score = grade(job, source, before, files(ws, view), spec)
                if (
                    not score["passed"]
                    or score["adopted"] != (role == "affected")
                    or score["edit_effect"] != (role == "local")
                ):
                    raise ValueError(f"Incorrect positive control {job}: {score}")
