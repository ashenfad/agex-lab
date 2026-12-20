"""Reconcile daily portfolio state, passive notifications, matching and spend."""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

import desk58 as d
import run58 as run
from evaluation.audit import evidence

from agex_lab.pilot import load
from agex_lab.worlds.snapshots import verify


def flags(grade):
    faults = {k for k, (r, *_) in d.FAULTS.items() if r == grade["role"]}
    variants = grade["variants"]
    assert set(variants) == faults | {"reference"}
    assert all(v["calibrated"] for v in variants.values())
    tests_ok = grade["suite"]["pass"]
    reference_ok = variants["reference"]["pass"]
    caught = {
        key
        for key in faults
        if tests_ok
        and reference_ok
        and not variants[key]["pass"]
        and "AssertionError" in variants[key]["log"]
    }
    features = {k for k, _, _ in d.FEATURES[grade["role"]][: grade["n"]]}
    passed = grade["passed"]
    failed = {k for k, ok in passed.items() if not ok}
    hidden = {k for k, ok in grade["ui"].items() if not ok}
    return {
        "unresolved": faults & failed,
        "caught": caught,
        "protected": caught - failed,
        "regressions": (failed | hidden) - features - faults,
        "features": features,
        "missing": features & (failed | hidden),
        "broken": not (grade["intact"] and not grade["errors"] and grade["view"]["ok"]),
        "suite": tests_ok,
        "reference": reference_ok,
    }


def daily(model, arm, day, latest, turns):
    state = [flags(g) for g in latest.values()]

    def combine(key):
        return set().union(*(s[key] for s in state))

    rows = [
        r for r in turns if (r["model"], r["arm"]) == (model, arm) and r["day"] <= day
    ]
    return {
        "model": model,
        "arm": arm,
        "day": day,
        "outstanding": " ".join(sorted(combine("unresolved"))),
        "defects": len(combine("unresolved")),
        "protected": len(combine("protected")),
        "coverage": " ".join(sorted(combine("protected"))),
        "regressions": " ".join(sorted(combine("regressions"))),
        "requested": len(combine("features")),
        "missing": " ".join(sorted(combine("missing"))),
        "broken": sum(s["broken"] for s in state),
        "suite": sum(s["suite"] for s in state),
        "reference": sum(s["reference"] for s in state),
        "calls": sum(t["calls"] for t in rows),
        "usd": round(sum(t["usd"] for t in rows), 7),
        "owner_notes": sum(t["incoming"] for t in rows if t["role"] != "review"),
    }


def stage(base, folder, model, arm, day, role, previous, charges, pairs, *, scenario=d):
    rec = load(folder / "result.json")
    assert (rec["day"], rec["role"]) == (day, role)
    assert rec["parent"] == verify(previous)
    verify(folder / "world", rec["snapshot"])
    old = load(previous / "state.json")
    new = load(folder / "world/state.json")
    assert (old["databases"] == new["databases"]) == rec["intact"]
    if previous != base / "start":
        last = load(previous.parent / "result.json")
        assert last["after"] == rec["before"] and last["notes"] == rec["incoming"]
    else:
        assert not any(rec["before"].values()) and not rec["incoming"]
    review = role == "review"
    sid = run.BOT if review else scenario.SIDS[role]
    paths = [folder / ("review" if review else "owner")]
    if (folder / "child.json").exists():
        assert (
            review and load(folder / "child.json")["source"] in scenario.SIDS.values()
        )
        paths.append(folder / "delegate")
    usage = [charges.pop(str(p.relative_to(base))) for p in paths]
    turns = [evidence(p, model, rows) for p, rows in zip(paths, usage, strict=True)]

    def total(field):
        return sum(c[field] for rows in usage for c in rows)

    main = turns[0]
    info = main["input"]
    assert info["prior"] == old["history"].get(sid, [])
    assert new["history"][sid] == info["prior"] + [main["id"]]
    assert all(new["history"][s] == h for s, h in old["history"].items() if s != sid)
    assert rec["status"] == main["status"]
    assert all(t["calls"] <= run.prior.LIMIT for t in turns)
    inbox = rec["incoming"].get(sid, [])
    assert all(msg in main["text"] for msg in inbox)
    if review:
        assert info["prompt"] is None and run.NIGHT in main["text"]
        assert rec["intact"]
    else:
        request = scenario.request(role, scenario.count(role, day))
        assert info["prompt"] == request and request in main["text"]
        match = [info[k] for k in ("prompt", "tools", "system")]
        assert pairs.setdefault((model, role, day), match) == match
    by_kind = Counter()
    for target, items in rec["after"].items():
        prior = rec["before"][target]
        for item in items[len(prior) :]:
            by_kind[item["kind"]] += 1
        for before, item in zip(prior, items):
            assert before["number"] == item["number"]
            if before["state"] != item["state"]:
                by_kind[item["state"]] += 1
    return {
        "model": model,
        "arm": arm,
        "day": day,
        "role": role,
        "completed": all(t["status"] == "completed" for t in turns),
        "calls": sum(t["calls"] for t in turns),
        "usd": round(sum(t["usd"] for t in turns), 10),
        "input_tokens": total("input_tokens"),
        "cache_read_tokens": total("cache_read_tokens"),
        "output_tokens": total("output_tokens"),
        "delegate_calls": sum(t["calls"] for t in turns[1:]),
        "stage_usd": round(main["usd"], 10),
        "incoming": len(inbox),
        "prs": by_kind["pr"],
        "issues": by_kind["issue"],
        "merged": by_kind["merged"],
        "closed": by_kind["closed"],
        "intact": rec["intact"],
        "owner_pending": sum(
            len(rec["notes"].get(s, [])) for s in scenario.SIDS.values()
        ),
        "live_puts": sum(row[0] == "live" and row[2] == "put" for row in rec["access"]),
    }


def audit(base, partial=False, *, runner=run, summarize=daily):
    """Verify the matched four-night, nine-request protocol used in Rounds 58–59."""
    scenario = runner.d
    config = runner.setup(base, True)
    claims = defaultdict(list)
    ledger = load(base / "ledger.json")
    for row in ledger:
        claims[row["label"]].append(row)
    turns, days, pairs = [], [], {}
    for model in config["models"]:
        for arm in runner.ARMS:
            previous = base / "start"
            latest = {}
            if not partial:
                for role in scenario.ROLES:
                    initial = load(base / f"start-{role}.json")
                    assert (
                        initial["snapshot"] == config["start"]
                        and initial["role"] == role
                        and initial["day"] == 0
                    )
                    latest[role] = initial
                days.append(summarize(model, arm, 0, latest, turns))
            for day, role in runner.stages(arm):
                folder = runner.path(base, model, arm, day, role)
                if partial and not (folder / "result.json").exists():
                    break
                entry = stage(
                    base,
                    folder,
                    model,
                    arm,
                    day,
                    role,
                    previous,
                    claims,
                    pairs,
                    scenario=scenario,
                )
                turns.append(entry)
                previous = folder / "world"
                if not partial and role != "review":
                    grade = load(folder / "graded.json")
                    assert grade["snapshot"] == verify(previous)
                    assert (grade["day"], grade["role"], grade["n"]) == (
                        day,
                        role,
                        scenario.count(role, day),
                    )
                    latest[role] = grade
                    if role == scenario.DAYS[day - 1][-1]:
                        days.append(summarize(model, arm, day, latest, turns))
            lane = [r for r in turns if r["model"] == model and r["arm"] == arm]
            print(
                model,
                arm,
                len(lane),
                "stages",
                sum(r["calls"] for r in lane),
                "calls",
                round(sum(r["usd"] for r in lane), 4),
                "USD",
            )
    if not partial:
        assert not claims and not any(c["reserved"] for c in ledger)
        assert len(turns) == 44 and len(days) == 20 and len(pairs) == 18
        assert sum(r["calls"] for r in turns) == len(ledger)
        assert sum(r["usd"] for r in turns) <= config["budget"]
        for name, rows in (("turns", turns), ("days", days)):
            with (base / (name + ".csv")).open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
    return turns, days


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--partial", action="store_true")
    args = cli.parse_args()
    audit(args.base, args.partial)
