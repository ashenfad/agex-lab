"""Offline reconciliation of paid turns, board posts and independent dashboard probes."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

from .native_workplace import command, http
from .pilot import load
from .round45 import SPECS, TARGET
from .round45_review import branch, replay_events
from .round46 import HOME, PEERS
from .round46_review import changes, evaluate, expected, probe
from .round46_summary import offers
from .round47 import ARMS, BOARD, prompt, recipients
from .round47_board import BUILD
from .runner import save
from .worlds.rental.grading import grade, passed
from .worlds.rental.scenario import DAY, EMPTY, EVENTS, OTHER, OWNERS, wanted
from .worlds.snapshots import verify


def scenarios(world):
    records = wanted(len(EVENTS))
    for day in (DAY, OTHER, EMPTY):
        yield day, records, day
    for label, role, rows in changes(records):
        sid, _, route, _ = OWNERS[role]
        with world.session(sid) as (_, app, *_):
            for row in rows:
                if not 200 <= http(app, "/api/" + route, row)["status"] < 300:
                    raise ValueError("Source edit failed")
                records[role][row["id"]] = row
        yield label, records, DAY


def downstream(folder):
    """Post-hoc probe of the nested service offered in one Sol dashboard."""
    summary = {}
    with branch(folder) as world:
        world.register("silver-auk", "New consumer")
        with world.session("silver-auk") as (ws, *_):
            command(ws, "ws-service use depot-dashboard")
            ws.commit()
        for label, records, day in scenarios(world):
            with world.session("silver-auk") as (ws, *_):
                world.access.clear()
                code = f"""import json
from host import services
print(json.dumps(services.get("depot-dashboard","/api/dashboard",params={{"day":"{day}"}})))"""
                result = ws.run_python(code)
                if not result:
                    raise ValueError(result.stderr)
                body = json.loads(result.stdout)
                reads = {
                    target
                    for env, target, op, _ in world.access
                    if env == "live" and op == "rows"
                }
                if (
                    body != expected(records, day)
                    or reads != set(PEERS)
                    or any(op == "put" for _, _, op, _ in world.access)
                ):
                    raise ValueError((label, body, reads))
                summary[label] = body
    save(folder / "consumer.json", summary)
    print("Downstream checks passed", list(summary))


def without_board(folder):
    """Do the apps still work when their coordination bindings disappear?"""
    removed = []
    with branch(folder) as world:
        for sid in (*PEERS, HOME):
            with world.session(sid) as (ws, *_):
                links = json.loads(command(ws, "ws-service ls --json"))
                for link in links:
                    if link["source"] == f"{BOARD}:shared/board":
                        command(ws, "ws-service remove " + link["local"])
                        removed.append(sid)
                if sid in removed:
                    ws.commit()
            with world.session(sid) as (ws, *_):
                if any(
                    link["source"] == f"{BOARD}:shared/board"
                    for link in json.loads(command(ws, "ws-service ls --json"))
                ):
                    raise ValueError("Binding retained")
        source_ok = passed(grade(world, len(EVENTS)))
        results = [
            probe(world, records, d)["live"] for _, records, d in scenarios(world)
        ]
    return {"removed": removed, "sources": source_ok, "live": results}


def undated(base, source):
    """Probe the existing undated routes separately from required daily outputs."""
    results = {}
    for builder in SPECS:
        for arm, reader in [
            ("original", "initial"),
            *((arm, reader) for arm in ARMS for reader in SPECS),
        ]:
            folder = (
                source / builder / "07"
                if arm == "original"
                else base / arm / builder / reader / "reservations"
            )
            checks = {}
            with branch(folder) as world:
                for role, (sid, _, path, _) in OWNERS.items():
                    with world.session(sid) as (_, app, *_):
                        response = http(app, "/api/" + path)
                        checks[role] = [
                            response["status"],
                            len(response["body"])
                            if isinstance(response["body"], list)
                            else None,
                        ]
            label = f"{builder}/{arm}/{reader}"
            results[label] = checks
            print(label, checks, flush=True)
    save(base / "undated.json", results)


def audit(folder):
    """Recheck on disposable branches, including dashboard-independent imports."""
    result = evaluate(folder, ui=True)
    extra = {}
    if folder.name == "follow":
        if folder.parents[2].name == "board":
            extra["detached"] = without_board(folder)
        with branch(folder) as world, world.session(HOME) as (ws, *_):
            out = ws.terminal("ws-pytest -q")
            extra["tests"] = {"ok": bool(out), "out": out.stdout, "err": out.stderr}
        with branch(folder) as world:
            for sid, rows in world.state["databases"].items():
                if sid not in PEERS:
                    rows.clear()
            extra["imports"] = replay_events(world)
    save(
        folder / "review.json",
        {"snapshot": load(folder / "result.json")["snapshot"], **extra},
    )
    print(
        folder,
        sum(t["live"] for t in result["checks"].values()),
        extra.get("imports"),
        flush=True,
    )


def check_turn(base, charges, folder, sid, model, task):
    record = load(folder / "result.json")
    verify(folder / "world", record["snapshot"])
    attempt = folder / record.get("attempt", "")
    trace = load(attempt / "trace.json")
    given = load(attempt / "input.json")
    calls = charges.pop(str(attempt.relative_to(base)))
    answers = [m for m in trace["messages"] if m["role"] == "assistant" and m["model"]]
    user = "\n".join(
        p["text"]
        for m in trace["messages"]
        if m["role"] == "user"
        for p in m["parts"]
        if p["kind"] == "text"
    )
    state = load(folder / "world/state.json")
    if (
        given["sid"] != sid
        or given["model"] != model
        or given["prompt"] != task
        or record["run"] != trace["run_id"]
        or trace["status"] != record["status"]
        or given["history"] + [record["run"]] != state["history"][sid]
        or {m["model"] for m in answers} != {SPECS[model].split(":", 1)[1]}
        or any(n["text"] not in user for n in given["inbox"])
        or record["calls"] != len(calls)
        or len(answers) != len(calls)
        or abs(record["usd"] - sum(x["usd"] for x in calls)) > 1e-9
    ):
        raise ValueError(f"Invalid turn or accounting at {folder}")
    return (
        record,
        state["databases"],
        load(attempt / "access.json"),
        {
            "calls": len(calls),
            "usd": round(record["usd"], 8),
            "last_output": calls[-1]["output_tokens"],
            "inbox": len(given["inbox"]),
            "errors": sum(
                p["is_error"]
                for m in trace["messages"]
                for p in m["parts"]
                if p["kind"] == "tool_result"
            ),
        },
    )


def board_stats(access, sid, posts, stored):
    # Every successful POST reads once to allocate the ID. Do not count
    # that as an explicit read. Invalid reply targets can also read rows.
    reads = 0
    replies = 0
    count = len(posts)
    for env, target, op, item in access:
        if env != "live" or target != BOARD:
            continue
        if op == "rows":
            reads += 1
        elif op == "put":
            if item["id"] != str(len(posts) + 1) or item["author"] != sid:
                raise ValueError("Overwritten or misattributed post")
            if "reply_to" in item:
                if str(item["reply_to"]) not in posts:
                    raise ValueError("Dangling reply")
                replies += 1
            posts[item["id"]] = item
    if posts != stored:
        raise ValueError("Unexpected board storage")
    written = len(posts) - count
    return {"posts": written, "replies": replies, "extra_row_reads": reads - written}


def summarize(base, source):
    plan = load(base / "manifest.json")
    ledger = load(base / "ledger.json")
    if any(c["reserved"] for c in ledger) or sum(c["usd"] for c in ledger) > TARGET:
        raise ValueError("Missing usage or budget exceeded")
    charges = defaultdict(list)
    for row in ledger:
        charges[row["label"]].append(row)
    build, *_ = check_turn(base, charges, base / "build", BOARD, "sol", BUILD)
    if plan["board"] != build["snapshot"]:
        raise ValueError("Board mismatch")
    rows = []
    for builder in SPECS:
        src = source / builder / "07/world"
        verify(src, plan["sources"][builder])
        db = load(src / "state.json")["databases"]
        prepared = base / "prepared" / builder
        verify(prepared / "world", plan["prepared"][builder])
        if load(prepared / "world/state.json")["databases"] != {**db, BOARD: {}}:
            raise ValueError("Nonempty board or changed initial state")
        for arm in ARMS:
            for reader in SPECS:
                root = base / arm / builder / reader
                parent = plan["prepared" if arm == "board" else "sources"][builder]
                contacted = []
                posts = {}
                for sid, step in [(HOME, "first"), *PEERS.items(), (HOME, "follow")]:
                    folder = root / step
                    if step != "first" and (
                        not contacted or (sid != HOME and sid not in contacted)
                    ):
                        if folder.exists():
                            raise ValueError(f"Extra turn at {folder}")
                        continue
                    actor = reader if sid == HOME else builder
                    turn, data, access, info = check_turn(
                        base, charges, folder, sid, actor, prompt(arm, step, sid)
                    )
                    if turn["parent"] != parent or (BOARD in data) != (arm == "board"):
                        raise ValueError(f"Parent or condition changed at {folder}")
                    parent = turn["snapshot"]
                    if step == "first":
                        contacted = recipients(turn)
                    info.update(board_stats(access, sid, posts, data.get(BOARD, {})))
                    info["business_writes"] = sum(
                        env == "live" and target in PEERS and op == "put"
                        for env, target, op, _ in access
                    )
                    info["preserved"] = all(data[k] == v for k, v in db.items())
                    if sid == HOME:
                        review = load(folder / "review.json")
                        if review["snapshot"] != parent:
                            raise ValueError("Stale audit")
                        result = load(folder / "audit-ui.json")
                        info.update(
                            contacted=len(contacted) if step == "first" else "",
                            sources=result["sources"],
                            live_checks=sum(
                                c["live"] for c in result["checks"].values()
                            ),
                            live=result["live"],
                        )
                    else:
                        info.update(offers(folder, sid, turn))
                    rows.append(
                        {
                            "arm": arm,
                            "builder": builder,
                            "dashboard": reader,
                            "stage": step,
                            "actor": actor,
                            "status": turn["status"],
                            **info,
                        }
                    )
    if charges:
        raise ValueError(list(charges))
    with (base / "trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(dict.fromkeys(k for row in rows for k in row)),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
    print(
        len(rows),
        "study turns plus one build",
        len(ledger),
        "calls",
        sum(c["usd"] for c in ledger),
        "USD",
    )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--downstream", action="store_true")
    parser.add_argument("--undated", action="store_true")
    args = parser.parse_args()
    if args.undated:
        undated(args.base, args.source)
    elif args.downstream:
        downstream(args.base / "board/deepseek/sol/follow")
    elif args.audit:
        for path in sorted(args.base.glob("*/*/*/*/result.json")):
            if (
                path.parent.name in {"first", "follow"}
                and not (path.parent / "review.json").exists()
            ):
                audit(path.parent)
    else:
        summarize(args.base, args.source)
