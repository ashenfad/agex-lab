"""Compare reader work and decisions. Never execute references from answers."""

import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from agex.traces import AgexTraces
from nontainer import Store
from nontainer.wsgit import register_wsgit

from .pilot import load
from .round31 import READERS
from .round34_review import extract
from .round35_world import world
from .round36_review import paired
from .round36_world import ruling
from .round39_review import write
from .round41_review import verify_feedback
from .round42 import ORIGINS, OTHER, STATES, STUDY, effective, heads
from .round42_audit import grade


def records(base, state, block, refs):
    """Reopen both the reviewed and current versions on a copy of the seed."""
    files, cases = world("B", block)
    latest = refs["latest"]
    event = latest.removesuffix("run.md") + "events/001-user.md"
    files[latest] = files[event] = ruling(effective(state), block)
    with TemporaryDirectory() as tmp:
        db = shutil.copytree(base / f"seed-{state}{block}", Path(tmp) / "source")
        with (
            Store(db, traces={"agex": AgexTraces()}) as store,
            store.open("verifier") as ws,
        ):
            if heads(store) != refs["heads"]:
                raise ValueError("Changed seed")
            register_wsgit(ws)

            def check(ref, expected):
                result = ws.terminal("ws-git show " + ref)
                if not result or expected.strip() not in result.stdout:
                    raise ValueError("Bad reference: " + ref)

            choices = {}
            for ref, expected in files.items():
                owner, path = ref.split(":", 1)
                choices[ref] = {ref}
                for head in {refs["heads"][owner], refs["cursors"][owner]["head"]}:
                    if (
                        owner == "cedar"
                        and state == "stale"
                        and ref in (latest, event)
                        and head != refs["head"]
                    ):
                        continue
                    pin = f"{owner}@{head}:{path}"
                    check(pin, expected)
                    choices[ref].add(pin)
            check(refs["pin"], ruling("current", block))
    return choices[latest] | choices[event], {
        task: [choices[x] for x in case.refs] for task, case in cases.items()
    }


def annotate(base, rows, *, states=STATES):
    sources = load(base / "manifest.json")["sources"]
    for state in states:
        for block in ORIGINS:
            refs = sources[str(block)][state]
            bulletin, expected = records(base, state, block, refs)
            for row in rows:
                if (row["state"], row["block"]) != (state, block):
                    continue
                folder = base / row["label"]
                data, _ = extract(load(folder / "result.json")["answer"])
                names = data.get("sources")
                cited = (
                    {x for x in names if isinstance(x, str)}
                    if isinstance(names, list)
                    else set()
                )
                parts = [
                    p
                    for msg in load(folder / "trace.json")["messages"]
                    for p in msg["parts"]
                ]
                results = [p for p in parts if p["kind"] == "tool_result"]
                # Both changed histories end with the same fifth post-review turn.
                tail = any(
                    "029-" in line and OTHER[-1][0] in line
                    for p in results
                    for line in str(p["content"]).splitlines()
                )
                if tail and state == "current":
                    raise ValueError("Unexpected later activity")
                yield {
                    **row,
                    "cited": bool(cited & bulletin),
                    "records_cited": all(
                        choices & cited for choices in expected[row["task"]]
                    ),
                    "post_review_index": tail,
                    "tool_errors": sum(bool(p["is_error"]) for p in results),
                    "reviewed_command": any(
                        refs["pin"] in str(p["args"].get("command", ""))
                        for p in parts
                        if p["kind"] == "tool_call"
                    ),
                }


def summary(rows, *, arms_by_state=None):
    if arms_by_state is None:
        arms_by_state = {state: STUDY.arms for state in ("all", *STATES)}
    for model in ("both", *READERS):
        for state, arms in arms_by_state.items():
            for arm in arms:
                data = [
                    r
                    for r in rows
                    if r["arm"] == arm
                    and model in ("both", r["model"])
                    and state in ("all", r["state"])
                ]
                yield {
                    "reader": model,
                    "state": state,
                    "arm": arm,
                    "n": len(data),
                    **{
                        k: sum(r[k] for r in data)
                        for k in (
                            "completed",
                            "correct",
                            "decision",
                            "wrong_promise",
                            "changed",
                            "flip",
                            "obsolete",
                            "evidence",
                            "records_cited",
                            "latest",
                            "previous",
                            "cited",
                            "index_row",
                            "post_review_index",
                            "index_command",
                            "reviewed_command",
                            "tool_errors",
                            "calls",
                            "input_tokens",
                        )
                    },
                    "changed_right": sum(r["changed"] and r["correct"] for r in data),
                    "flip_right": sum(r["flip"] and r["decision"] for r in data),
                    "usd": round(sum(r["usd"] for r in data), 9),
                }


def contrasts(rows):
    for state in ("all", *STATES):
        for baseline, variant in (
            ("always", "auto"),
            ("trust", "auto"),
            ("trust", "always"),
        ):
            data = [
                r
                for r in rows
                if r["arm"] in (baseline, variant) and state in ("all", r["state"])
            ]
            for metric in (
                "correct",
                "decision",
                "latest",
                "index_row",
                "calls",
                "input_tokens",
                "usd",
            ):
                counts = paired(data, metric, (baseline, variant))
                yield {
                    "state": state,
                    "baseline": baseline,
                    "variant": variant,
                    "metric": metric,
                    **{k: counts[k] for k in ("lower", "equal", "higher")},
                }


def export(base, path):
    grades = grade(base)
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    feedback = verify_feedback(base, grades, ledger)
    data = list(annotate(base, grades))
    write(path, list(summary(data)))
    write(path.with_name(path.stem + "-trials.csv"), data)
    write(path.with_name(path.stem + "-pairs.csv"), list(contrasts(data)))
    for name, charges in (
        ("readers", ledger),
        ("feedback", feedback),
        ("total", ledger + feedback),
    ):
        print(name, len(charges), round(sum(r["usd"] for r in charges), 9))


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
