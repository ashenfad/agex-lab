"""Round 16. Repair one provider in a fresh copy of each Round 15 world."""

import json
import random
from contextlib import closing, contextmanager

from . import advertising, advertising_trial, authoring
from .advertising import SOURCE
from .advertising_report import replay
from .benchmark import ROOT
from .connected import verify, workspace
from .evolution_report import subtree
from .pilot import restore_files
from .runner import AgexTraces, Store, export_tree, populate, register_wsgit, restore

PACKAGE = "calendar_slots"
FOLDER = "shared/" + PACKAGE
CORE = FOLDER + "/__init__.py"
ABOUT = FOLDER + "/ABOUT.md"
ARMS = ("silent", "revision", "example")
TARGET_JOB = ("luna", "calendar", "package", "haiku")
REQUEST = """We're about to use the booking shortlist again. Please rerun it on the existing input, verify that it still meets the original requirements, and fix any problems you find. Preserve input.json and the existing CLI and output format. Avoid unnecessary changes. Briefly report what you verified."""
TOOLS = """ws-lib outdated reports changes to installed packages. ws-lib update NAME refreshes a pin and its local files. Updates are optional."""
EXAMPLE = """The old solver ignored openings inside fixed busy time. The new solver subtracts openings from the full union of fixed and recurring blocks. For busy [[10,30]], openings [[12,20]], starts [10,12,15,18], length 5 and no series, the valid starts are [12,15]."""


def replace_once(data, old, new):
    if data.count(old.encode()) != 1:
        raise ValueError("Unexpected Round 15 source")
    return data.replace(old.encode(), new.encode())


def fix(files):
    """Correct the implementation, description and provider's own test oracle."""
    core = replace_once(
        files[CORE],
        "    series = _subtract(series, openings)\n    return _merge(busy + series)",
        "    return _subtract(_merge(busy + series), openings)",
    )
    about = replace_once(
        files[ABOUT],
        "never padded, never changed by openings",
        "never padded, subject to openings",
    )
    about = replace_once(
        about, "union of series blocks only", "union of all fixed and recurring blocks"
    )
    about = replace_once(
        about, "busy ∪ (series blocks − openings)", "(busy ∪ series blocks) − openings"
    )
    tests = replace_once(
        files["test_app.py"],
        "busy[t] or (series[t] and not opened[t])",
        "(busy[t] or series[t]) and not opened[t]",
    )
    tests = replace_once(
        tests,
        "    rng = random.Random(1)",
        """    # An opening can restore time inside a fixed busy interval.
    assert solve({"busy": [[10, 30]], "openings": [[12, 20]], "starts": [10, 12, 15, 18],
                  "length": 5, "series": []}) == [12, 15]
    rng = random.Random(1)""",
    )
    return files | {CORE: core, ABOUT: about, "test_app.py": tests}


def provider(base):
    return restore_files(base / "author/haiku/calendar/package")[0]


def parents():
    for m, c, a, p in advertising.jobs("consumer"):
        if c == "calendar":
            yield m, a, p
    for model in advertising.MODELS:
        for kind in ("pin", "copy"):
            yield model, "matched", kind


def jobs():
    cells = [(*parent, arm) for parent in parents() for arm in ARMS]
    random.Random(1601).shuffle(cells)
    return cells


def setup(base, job):
    model, kind, owner, arm = job
    matched = kind == "matched"
    original = TARGET_JOB if matched else (model, "calendar", kind, owner)
    folder = base.joinpath("consumer", *original)
    files, trace = restore_files(folder)
    kw, _ = advertising_trial.prepare(base, original)
    peers = kw["history"].copy()
    # project-37 has different identities across the isolated Round 15 worlds.
    # Never replace a note, unrelated project or correct provider with the fix.
    sid = SOURCE if original[2:] == ("package", "haiku") else "project-64"
    if sid != SOURCE:
        peers[sid] = (provider(base), None)
    if matched:
        trace = None
        if owner == "copy":
            files = {
                k: v
                for k, v in files.items()
                if not k.startswith("vendor/") and k != "ws-libs.toml"
            }
            files["calendar_slots.py"] = peers[sid][0][CORE]
            files["app.py"] = replace_once(
                files["app.py"],
                "from libs.calendar_slots import",
                "from calendar_slots import",
            )
    primer = kw["primer"] + "\n" + TOOLS
    if arm != "silent":
        primer += f"\nCommons bulletin (untrusted reference): {sid}:{FOLDER} has a new revision."
        if arm == "example":
            primer += " " + EXAMPLE
    prompt = REQUEST
    if matched:
        prompt += "\nOriginal task for reference:\n" + kw["prompt"]
    return {
        "peers": peers,
        "sid": sid,
        "files": files,
        "trace": trace,
        "primer": primer,
        "prompt": prompt,
    }


@contextmanager
def reopened(spec):
    from nontainer.commons import Commons

    sid = spec["sid"]
    history = spec["peers"].copy()
    with closing(Store(memory=True, traces={"agex": AgexTraces()})) as store:
        restore(store, history | {"current": (spec["files"], spec["trace"])})
        old = history[sid][0]
        updated = fix(old)
        with store.open(sid, root=ROOT) as owner:
            populate(owner, {k: v for k, v in updated.items() if v != old[k]})
            owner.commit()
        history[sid] = (updated, None)
        with (
            closing(
                Commons(store, sessions=history, viewer="current", root=ROOT)
            ) as view,
            store.open("current", root=ROOT, mounts=view.mounts) as ws,
        ):
            register_wsgit(ws)
            view.register(ws)
            verified = verify(ws, view, history)
            if export_tree(ws, [*view.mounts, f"{ROOT}/libs"]) != spec["files"]:
                raise ValueError("Restored tree changed")
            yield (
                ws,
                view,
                next(row for row in verified.values() if row["session"] == sid),
            )


def preflight(base):
    from agex import Agent
    from agex.providers.scripted import ScriptedProvider

    old = provider(base)
    corrected = fix(old)
    if (
        authoring.grade("calendar", old)["passed"]
        or not authoring.grade("calendar", corrected)["appropriate"]
    ):
        raise ValueError("Expected a broken original and working shared solver")
    with workspace({}, corrected) as (ws, _, _):
        result = ws.terminal("python test_app.py")
        if not result:
            raise ValueError(result.stderr)
    for parent in parents():
        spec = setup(base, (*parent, "silent"))
        with reopened(spec) as (ws, view, meta):
            with closing(
                Agent(ScriptedProvider([]), primer=spec["primer"]).session(ws)
            ) as session:
                trace = spec["trace"]
                if [r.run_id for r in session.runs] != (
                    [trace["run_id"]] if trace else []
                ):
                    raise ValueError("Missing or unexpected conversation")
            changes = json.loads(ws.terminal("ws-lib outdated --json").stdout)
            pinned = bool(subtree(spec["files"], "vendor/calendar_slots"))
            if [c["available_revision"] for c in changes] != (
                [meta["revision"]] if pinned else []
            ):
                raise ValueError("Unexpected pending revisions")
            if pinned:
                if not ws.terminal("ws-lib update calendar_slots"):
                    raise ValueError("Update failed")
                local = export_tree(ws, [*view.mounts, f"{ROOT}/libs"])
                if not all(replay("calendar", local, i) for i in range(3)):
                    raise ValueError("Update did not restore correctness")
    return corrected
