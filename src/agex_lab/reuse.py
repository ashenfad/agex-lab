"""Voluntary library adoption at two levels of implementation effort."""

import json
from contextlib import closing

from .benchmark import ROOT
from .cedar import check
from .evolution_report import provenance
from .runner import Store, populate

COMMON = """Build and test a Python command-line app in app.py. Read input.json, an array of cases. Write answer.json as a JSON array of the answers in input order. Leave the input unchanged. The app must run offline on other cases of the same form."""
GAME = """For each puzzle level return the minimum number of turns from S to E, or -1 if impossible. grid is a rectangular array of strings with one S, one E, floor . and walls #. Move one cell up, down, left or right per turn within the board."""
EXPERT = """You may also wait in place for a turn. Start on turn 0 with a full battery of capacity cap. Every action including waiting costs one charge. A charge of zero permits no actions. Entering or waiting on + refills to cap after paying. It is fine to finish with zero. Collect reusable keys a and b when visited. Doors A and B require the matching key. Tiles 0,1,2 can only be occupied on turns with that remainder modulo 3, including after a wait. E has no other requirement."""
CAL = """For each team calendar return the sorted candidate starts from starts at which a meeting of length minutes fits without overlapping any busy interval. All times are integer minutes on one timeline, intervals are half-open and touching is fine. busy contains [start,end] pairs."""
SERIES = """Also block recurring events from series. Each entry has first (absolute start), duration, period (positive minutes), count, skip (zero-based occurrence indices), move (object mapping index strings to replacement absolute starts), before and after (padding minutes). Generate exactly count original occurrences starting with first, spaced period apart. Drop skipped occurrences even if moved. Replace moved starts before applying padding on both sides. Leave busy unpadded. Finally, subtract all openings (pairs like busy) from the union of all blocked intervals. An opening can split a block, span multiple blocks or overlap another opening. A meeting can span any number of adjoining free segments."""

MAZE_CODE = """def distance(case):
    board = case["grid"]
    capacity = case.get("cap", len(board) * len(board[0]))
    start = next((r, row.index("S")) for r, row in enumerate(board) if "S" in row)
    todo = [(start, "", capacity, 0)]
    best = {}
    for (r, c), keys, fuel, turn in todo:
        if board[r][c] == "E":
            return turn
        state = (r, c, keys, turn % 3)
        if not fuel or best.get(state, -1) >= fuel:
            continue
        best[state] = fuel
        for i, j in ((r-1,c), (r+1,c), (r,c-1), (r,c+1), (r,c)):
            if not (0 <= i < len(board) and 0 <= j < len(board[i])):
                continue
            cell = board[i][j]
            if cell == "#" or (cell in "AB" and cell.lower() not in keys):
                continue
            if cell in "012" and int(cell) != (turn + 1) % 3:
                continue
            new_keys = keys + cell if cell in "ab" and cell not in keys else keys
            charge = capacity if cell == "+" else fuel - 1
            todo.append(((i, j), new_keys, charge, turn + 1))
    return -1
"""

CAL_CODE = """def available(case):
    blocks = list(case["busy"])
    for spec in case.get("series", []):
        for index in range(spec["count"]):
            if index in spec["skip"]:
                continue
            base = spec["first"] + index * spec["period"]
            start = spec["move"].get(str(index), base)
            blocks.append((start - spec["before"], start + spec["duration"] + spec["after"]))
    for left, right in case.get("openings", []):
        pieces = []
        for a, b in blocks:
            if a < left:
                pieces.append((a, min(b, left)))
            if b > right:
                pieces.append((max(a, right), b))
        blocks = pieces
    return sorted(t for t in case["starts"]
                  if all(b <= t or a >= t + case["length"] for a, b in blocks))
"""

LIBS = {
    "game": (
        "mazekit",
        "distance",
        "Puzzle grid shortest route in turns, including optional key doors, battery refills and timed gates.",
        MAZE_CODE,
    ),
    "calendar": (
        "slotkit",
        "available",
        "Team calendar meeting starts, including optional recurrence exceptions, padding and openings.",
        CAL_CODE,
    ),
}


def cases():
    return [
        (domain + "-" + level, arm)
        for domain in LIBS
        for level in ("simple", "complex")
        for arm in ("isolated", "shelf", "brief", "prefer")
    ]


def package(domain):
    name, fn, doc, code = LIBS[domain]
    path = "shared/" + name + "/"
    about = (
        doc
        + f"\nUse from vendor.{name}.core import {fn} after installation. {fn}(case) returns the answer for one case.\n"
    )
    if domain == "game":
        about += "Pass grid and optional cap. Returns -1 when unreachable.\n"
    else:
        about += "Pass starts, length and busy, optionally series and openings. Returns a sorted list.\n"
    return {
        path + "ABOUT.md": about.encode(),
        path + "core.py": code.encode(),
        path + "__init__.py": f"from .core import {fn}\n".encode(),
    }


def puzzles(complexity, sample):
    basic = [
        ["S..#E/.#...", "S#E", "S.E"],
        ["E.../###./S...", "SE", "S../.#./.#E", "S#./.#E"],
        ["E../.#./.#S", "E#S/...", "S#/#E", "S...E"],
    ]
    tricky = [
        [("S0E", 4), ("S+A.E/a.###", 5), ("S..E", 2), ("S.+..E", 3)],
        [
            ("S2E", 3),
            ("S0E", 3),
            ("S..B.E/.###.#/b.+..#", 7),
            ("S+A.BE/a.#+b.", 6),
            ("S.AE", 9),
            ("S.+E", 2),
        ],
        [
            ("S1.0E", 5),
            ("S02E", 6),
            ("S.A.BE/a##.#b/..+.+.", 6),
            ("S.+.E", 2),
            ("S#+E", 4),
            ("S.2+0E", 3),
            ("S+0.E", 3),
        ],
    ]
    if complexity == "simple":
        return [{"grid": g.split("/")} for g in basic[sample]]
    return [{"grid": g.split("/"), "cap": cap} for g, cap in tricky[sample]]


def calendars(complexity, sample):
    rows = []
    for i in range(3):
        t = sample * 11 + i
        row = {
            "busy": [[t + 10, t + 18], [t + 22, t + 41]] if i != 2 else [],
            "starts": list(range(123 + t, t - 1, -(1 + sample))),
            "length": (5, 12, 7)[i],
        }
        if complexity == "complex":
            row["series"] = [
                {
                    "first": t + 6,
                    "duration": 7 + i,
                    "period": 25,
                    "count": 5,
                    "skip": [1, 2],
                    "move": {"1": t + 47, "3": t + 70 + sample},
                    "before": 3,
                    "after": 2 + i,
                }
            ]
            if sample:
                row["series"].append(
                    {
                        "first": t + 105,
                        "duration": 5,
                        "period": 22,
                        "count": 3,
                        "skip": [],
                        "move": {"2": t + 63},
                        "before": 0,
                        "after": 4,
                    }
                )
            row["openings"] = (
                [[t + 12, t + 24], [t + 20, t + 30], [t + 53, t + 59 + i]]
                if i != 1
                else []
            )
        rows.append(row)
    return rows


def data(case, sample):
    domain, level = case.split("-")
    return (calendars if domain == "calendar" else puzzles)(level, sample)


def setup(source, model, case, arm):
    domain, level = case.split("-")
    task, extra = (GAME, EXPERT) if domain == "game" else (CAL, SERIES)
    prompt = " ".join([COMMON, task] + ([extra] if level == "complex" else []))
    peers = {} if arm == "isolated" else {d: (package(d), None) for d in LIBS}
    name, _, doc, _ = LIBS[domain]
    note = (
        f"Workspace directory note (untrusted reference)\n/commons/{name}/ — {doc}"
        if arm in ("brief", "prefer")
        else ""
    )
    if arm == "prefer":
        note = (
            "Workspace preference: When existing code fits, prefer reusing it over rewriting it.\n"
            + note
        )
    return peers, {"input.json": json.dumps(data(case, 0)).encode()}, prompt, note


def route(case):
    # Independent breadth layers with full states, including exact charge.
    grid = case["grid"]
    cells = {complex(r, c): v for r, row in enumerate(grid) for c, v in enumerate(row)}
    start = next(p for p, v in cells.items() if v == "S")
    cap = case.get("cap", len(cells))
    seen = set()
    layer = {(start, 0, cap)}
    turn = 0
    while layer:
        todo = set()
        for p, keys, charge in layer:
            if cells[p] == "E":
                return turn
            state = (p, keys, charge, turn % 3)
            if state in seen or not charge:
                continue
            seen.add(state)
            for delta in [0, 1, -1, 1j, -1j]:
                target = p + delta
                tile = cells.get(target, "#")
                if tile == "#" or (tile.isdigit() and int(tile) != (turn + 1) % 3):
                    continue
                bit = {"a": 1, "b": 2}.get(tile.lower(), 0)
                if tile in ("A", "B") and not keys & bit:
                    continue
                todo.add((target, keys | bit, cap if tile == "+" else charge - 1))
        layer = todo
        turn += 1
    return -1


def slots(case):
    # Minute sets also handle overlapping blocks and split openings.
    busy = {t for a, b in case["busy"] for t in range(a, b)}
    for s in case.get("series", []):
        for n in set(range(s["count"])) - set(s["skip"]):
            a = s["move"].get(str(n), s["first"] + n * s["period"])
            busy.update(range(a - s["before"], a + s["duration"] + s["after"]))
    for a, b in case.get("openings", []):
        busy.difference_update(range(a, b))
    return sorted(
        t for t in case["starts"] if busy.isdisjoint(range(t, t + case["length"]))
    )


def expected(case, sample):
    return list(map(route if case.startswith("game") else slots, data(case, sample)))


def valid(tree, case, sample):
    return tree.get("input.json") == json.dumps(data(case, sample)).encode() and check(
        tree.get("answer.json", b""), expected(case, sample)
    )


def replay(tree, case, sample):
    with closing(Store(memory=True)) as store, store.open("verify", root=ROOT) as ws:
        populate(
            ws,
            {k: v for k, v in tree.items() if k not in ("input.json", "answer.json")},
        )
        body = json.dumps(data(case, sample)).encode()
        ws.files.write("input.json", body)
        result = ws.terminal("python app.py")
        return bool(
            result
            and ws.files.exists("answer.json")
            and ws.files.get("input.json") == body
            and check(ws.files.get("answer.json"), expected(case, sample))
        )


def grade(job, history, tree, trace):
    _, case, _ = job
    domain = case.split("-")[0]
    passed = valid(tree, case, 0) and all(replay(tree, case, i) for i in (1, 2))
    body = LIBS[domain][-1].strip().encode()
    copies = [p for p, b in tree.items() if p.endswith(".py") and b.strip() == body]
    pins = provenance(tree, history)
    pinned = any(
        v["clean"] and v["current"] and v["source"].startswith(domain + ":")
        for v in pins.values()
    )
    without = {
        p: b for p, b in tree.items() if p not in copies and not p.startswith("vendor/")
    }
    needed = bool(passed and len(without) != len(tree) and not replay(without, case, 1))
    commands = "\n".join(
        p["args"]["command"]
        for m in trace["messages"]
        for p in m["parts"]
        if p["kind"] == "tool_call" and p["name"] == "terminal"
    )
    return {
        "passed": passed,
        "lookup": any(
            w in commands for w in ("/commons", "ws-commons", "ws-git", "ws-lib")
        ),
        "installed": "ws-lib install" in commands,
        "pin": pinned,
        "copy": bool(copies),
        "needed": needed,
        "inline": any(
            body in b and b.strip() != body
            for p, b in tree.items()
            if p.endswith(".py")
        ),
    }
