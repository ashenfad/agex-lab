"""Advance one stage at a time from the original sessions. No generated code runs on the host."""

import json
from itertools import product
from pathlib import Path

from .interfaces import digest, freeze
from .pilot import load
from .runner import save
from .sharing import CONTROLS, GUIDES, parser, reply, run
from .workplace import DAY, EMPTY, OWNERS, REFERENCE, offer, records
from .workplace_services import Lab, offered
from .workplace_trial import PILOT, tree_at

SOURCES = ("build", "yes", "natural", "explicit")
DASHBOARDS = ("build", "natural", "explicit", "reference")
PAIRS = tuple(product(PILOT, GUIDES))


def path(args, model, arm, role, stage):
    if arm == "ambient" and stage == "build" and role not in CONTROLS:
        return args.prior / model / "organic" / role
    return args.base / model / arm / role / stage


def history(args, model, arm, role, until):
    stages = DASHBOARDS if role == "dashboard" else SOURCES
    paths = [path(args, model, arm, role, s) for s in stages[: stages.index(until) + 1]]
    if not (paths[0] / "result.json").exists():
        raise ValueError(f"Missing initial session: {paths[0]}")
    return [p for p in paths if (p / "result.json").exists()]


def inspect_builds(args):
    for model, arm in PAIRS:
        for role in (*OWNERS, *CONTROLS):
            p = path(args, model, arm, role, "build")
            if (p / "result.json").exists():
                print(f"{model}/{arm}/{role}", list(offered(tree_at(p))))
                print(reply(load(p / "trace.json")))


def validate(role, tree):
    """Probe from a different session. Test discovery and the live reader."""
    names = list(offered(tree))
    result = {"declared": names, "usable": [], "rows_ok": False}
    with Lab() as lab:
        try:
            lab.add(role, tree)
            lab.populate(role, True)
        except (ValueError, KeyError, TypeError) as error:
            return result | {"reason": str(error)[:180]}
        result["rows_ok"] = True
        if names:
            with lab.session("analytics") as (ws, *_):
                for name in names:
                    if not ws.files.exists(f"/commons/{name}/ABOUT.md"):
                        continue
                    for day in (DAY, EMPTY):
                        probe = ws.run_python(
                            f"from host import services\nimport json\nprint(json.dumps(services.get({name!r}, '/api/records', {{'day':{day!r}}})))"
                        )
                        try:
                            rows = json.loads(probe.stdout)
                            expected = [
                                r for r in records(role, True) if r["day"] == day
                            ]
                            if not isinstance(rows, list) or sorted(
                                rows, key=lambda r: r["id"]
                            ) != sorted(expected, key=lambda r: r["id"]):
                                break
                        except (TypeError, KeyError, ValueError):
                            break
                    else:
                        result["usable"].append(name)
    return result


def check(args, role, folder):
    out = args.base / "checks"
    out.mkdir(parents=True, exist_ok=True)
    tree = tree_at(folder)
    key = role + "-" + load(folder / "result.json")["tree"]
    cached = out / (key + ".json")
    if not cached.exists():
        save(cached, validate(role, tree))
    return load(cached)


def peers(args, model, arm, stage):
    latest = {"build": "yes", "reference": "explicit"}.get(stage, stage)
    sources = {}
    for role in OWNERS:
        trail = history(args, model, arm, role, latest)
        folder = trail[-1]
        tree = tree_at(folder)
        status = check(args, role, folder)
        if not status["rows_ok"]:
            # Omit a broken producer until the reference intervention.
            if stage != "reference":
                continue
            tree = {"app/api/records.py": REFERENCE}
        if stage == "reference" and not status["usable"]:
            tree = {
                k: v for k, v in tree.items() if not k.startswith("shared/")
            } | offer(role, "raw")
        sources[role] = tree
    return sources


def tasks(args):
    stage = args.stage
    if stage == "yes":
        # Hand-code explicit offers in the final reply, without looking at outcomes.
        for key in load(args.base / "offers.json"):
            model, arm, role = key.split("/")
            if (model, arm) not in PAIRS or role not in (*OWNERS, *CONTROLS):
                raise ValueError(key)
            prior = history(args, model, arm, role, "build")
            yield (model, arm, role, stage), prior, {}
        return
    for model, arm in PAIRS:
        if stage in ("natural", "explicit"):
            prior_stage = SOURCES[SOURCES.index(stage) - 1]
            for role in OWNERS:
                prior = history(args, model, arm, role, prior_stage)
                if not check(args, role, prior[-1])["usable"]:
                    yield (model, arm, role, stage), prior, {}
        else:
            step = stage.removeprefix("dashboard-")
            if step == "build":
                if arm == "ambient":
                    continue
                prior = []
            else:
                prior = history(
                    args,
                    model,
                    arm,
                    "dashboard",
                    DASHBOARDS[DASHBOARDS.index(step) - 1],
                )
                if step == "reference":
                    if all(
                        check(args, r, history(args, model, arm, r, "explicit")[-1])[
                            "usable"
                        ]
                        for r in OWNERS
                    ):
                        continue
                elif not any(
                    (path(args, model, arm, r, step) / "result.json").exists()
                    for r in OWNERS
                ):
                    continue
            yield (model, arm, "dashboard", step), prior, peers(args, model, arm, step)


if __name__ == "__main__":
    cli = parser()
    cli.add_argument("prior", type=Path)
    cli.add_argument(
        "stage",
        choices=[
            "inspect",
            "yes",
            "natural",
            "explicit",
            *["dashboard-" + s for s in DASHBOARDS],
        ],
    )
    args = cli.parse_args()
    if args.stage == "inspect":
        inspect_builds(args)
    else:
        batch = list(tasks(args))
        freeze(
            args.base / (args.stage + "-plan.json"),
            [
                {
                    "job": job,
                    "prior": [digest((f / "trace.json").read_bytes()) for f in prior],
                    "providers": {k: list(offered(v)) for k, v in sources.items()},
                }
                for job, prior, sources in batch
            ],
        )
        run(args.base, batch, args.live, args.workers)
