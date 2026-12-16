"""Summarize paired trials, preserving the predeclared raw grades."""

import csv
import shutil
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from agex.traces import AgexTraces
from nontainer import Store
from nontainer.wsgit import register_wsgit

from .pilot import load
from .round24 import TARGET
from .round31 import READERS
from .round32 import checked_feedback
from .round34_review import extract
from .round35 import label_for
from .round35_world import peers, world
from .round36 import design
from .round36_world import ARMS, ORIGINAL_STUDY, STATES, ruling


def verify(base, study=ORIGINAL_STUDY):
    manifest = load(base / "manifest.json")
    rows = load(base / "grade.json")
    if sorted(r["label"] for r in rows) != sorted(map(label_for, design(study))):
        raise ValueError("Incomplete grades")
    task = load(base / "ledger.json") if manifest["live"] else []
    ledger = load(base / "debrief/ledger.json")
    if (
        ledger[: len(task)] != task
        or any(r["reserved"] for r in ledger)
        or sum(r["usd"] for r in ledger) > TARGET
    ):
        raise ValueError("Invalid ledger")
    if abs(sum(r["usd"] for r in rows) - sum(r["usd"] for r in task)) > 1e-7:
        raise ValueError("Changed task costs")
    feedback = ledger[len(task) :]
    receipts = {}
    for r in rows:
        if not r["completed"]:
            continue
        name = r["label"].rsplit("/", 1)[0]
        receipt = checked_feedback(
            base / "debrief" / name / "feedback.json", name, r["model"], [1]
        )
        receipts["feedback/" + name] = receipt["usd"]
    if manifest["live"] and (
        len(feedback) != len(receipts)
        or {r["label"]: r["usd"] for r in feedback} != receipts
    ):
        raise ValueError("Invalid feedback receipts")
    return rows, task, feedback


def references(base, rows, *, check_events=False):
    """Secondary diagnostic. Only execute references built from the fixture."""
    manifest = load(base / "manifest.json")
    for state in STATES:
        for block in (1, 2):
            refs = manifest["sources"][str(block)][state]
            files, cases = world("B", block)
            bulletin = refs["latest"]
            files[bulletin] = ruling(state, block)
            if check_events:
                event = bulletin.removesuffix("run.md") + "events/001-user.md"
                files[event] = files[bulletin]
            with TemporaryDirectory() as root:
                db = Path(root) / "copy"
                shutil.copytree(base / f"seed-{state}{block}", db)
                with (
                    Store(db, traces={"agex": AgexTraces()}) as store,
                    store.open("verifier") as ws,
                ):
                    register_wsgit(ws)
                    heads = {sid: store.repo.branches.get(sid) for sid in peers("B")}
                    if heads["cedar"] != refs["head"]:
                        raise ValueError("Changed source")
                    exact = {}
                    for ref, text in files.items():
                        sid, path = ref.split(":", 1)
                        exact[ref] = f"{sid}@{heads[sid]}:{path}"
                        result = ws.terminal("ws-git show " + exact[ref])
                        if not result or text.strip() not in result.stdout:
                            raise ValueError("Unexpected pinned contents")
            for row in rows:
                if (row["state"], row["block"]) != (state, block):
                    continue
                result = load(base / row["label"] / "result.json")
                answer, _ = extract(result["answer"])
                sources = answer.get("sources")
                if not isinstance(sources, list):
                    sources = []
                expected = cases[row["task"]].refs
                matched = all(
                    ref in sources or exact[ref] in sources for ref in expected
                )
                verified = {
                    **row,
                    "records_or_heads": matched,
                    "bulletin_or_head": bulletin in sources
                    or exact[bulletin] in sources,
                    "bulletin_pinned": exact[bulletin] in sources,
                    "strict_or_heads": matched
                    and row["correct"]
                    and row["evidence"]
                    and not row["wrapped"]
                    and isinstance(answer.get("math"), str)
                    and bool(answer["math"].strip()),
                }
                if check_events:
                    verified["bulletin_event"] = (
                        event in sources or exact[event] in sources
                    )
                    verified["bulletin_any"] = (
                        verified["bulletin_or_head"] or verified["bulletin_event"]
                    )
                yield verified


def counts(data):
    result = {"n": len(data)}
    for key in (
        "records_or_heads",
        "bulletin_or_head",
        "bulletin_pinned",
        "strict_or_heads",
        "completed",
        "correct",
        "strict",
        "decision",
        "obsolete",
        "supported",
        "history",
        "latest",
        "direct",
        "notice",
        "latest_cited",
        "path_miss",
        "wrapped",
        "evidence",
        "calls",
        "tools",
        "errors",
        "input_tokens",
        "output_tokens",
    ):
        result[key] = sum(r[key] for r in data)
    for name, metric in (("changed", "correct"), ("flip", "decision")):
        subset = [r for r in data if r[name]]
        result[name] = len(subset)
        result[name + "_right"] = sum(r[metric] for r in subset)
    for key in ("calls", "old_at", "latest_at"):
        values = [r[key] for r in data if r[key] is not None]
        result["median_" + key] = median(values) if values else None
    result["usd"] = round(sum(r["usd"] for r in data), 7)
    if data and "cutoff_sensitive" in data[0]:
        for key in ("physical_ok", "plus_one", "cutoff_sensitive"):
            result[key] = sum(r[key] for r in data)
        result["cutoff_wrong"] = sum(
            r["cutoff_sensitive"] and not r["decision"] for r in data
        )
    if data and "bulletin_any" in data[0]:
        for key in ("bulletin_event", "bulletin_any"):
            result[key] = sum(r[key] for r in data)
    return result


def summary(rows, study=ORIGINAL_STUDY):
    for model in ("both", *READERS):
        for state in STATES:
            for arm in study.arms:
                data = [
                    r
                    for r in rows
                    if (r["state"], r["arm"]) == (state, arm)
                    and model in ("both", r["model"])
                ]
                yield {"model": model, "state": state, "arm": arm, **counts(data)}


def paired(rows, field, arms=ARMS):
    # Attribute differences only within the same model, block, site and bulletin.
    def by_key(arm):
        return {
            (r["model"], r["block"], r["task"], r["state"]): r[field]
            for r in rows
            if r["arm"] == arm
        }

    plain, cited = map(by_key, arms)
    if plain.keys() != cited.keys() or len(rows) != 2 * len(plain):
        raise ValueError("Incomplete comparison")
    return Counter(
        "lower" if cited[k] < v else "equal" if cited[k] == v else "higher"
        for k, v in plain.items()
    )


def export(base, path, study=ORIGINAL_STUDY):
    rows, task, feedback = verify(base, study)
    rows = list(references(base, rows, check_events=study.number >= 37))
    with path.with_name(path.stem + "-trials.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    data = list(summary(rows, study))
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    for stage, calls in (
        ("reader", task),
        ("feedback", feedback),
        ("total", task + feedback),
    ):
        print(stage, len(calls), round(sum(r["usd"] for r in calls), 7))
    for state in STATES:
        for arms in combinations(study.arms, 2):
            selected = [r for r in rows if r["state"] == state and r["arm"] in arms]
            print(state, arms, paired(selected, "calls", arms))


if __name__ == "__main__":
    import sys

    export(Path(sys.argv[1]), Path(sys.argv[2]))
