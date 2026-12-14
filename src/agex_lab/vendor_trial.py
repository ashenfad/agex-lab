"""Lab-only vendoring command and paired install/update tasks. No external packages."""

import json
import random
import re
import tomllib
from contextlib import closing
from pathlib import Path

from nontainer import Mount, Store
from termish import CommandResult

from .benchmark import ROOT, Tree
from .commons_view import MOUNT, VIEW, Commons, projection
from .discovery import revision
from .interfaces import digest, freeze
from .pilot import restore_files
from .runner import MODELS, PRIMER, populate

LOCK = "ws-libs.toml"
ARMS = ("plain", "copy", "managed")
USAGE = "ws-lib install NAME | update NAME | ls"
GUIDE = {
    "plain": "",
    "copy": "Copy packages from /commons/ into vendor/ with cp -r. Import from vendor.NAME. "
    "Replace the whole package when updating. sys.path is unavailable.",
    "managed": "ws-lib install NAME copies a package from /commons/ into vendor/ and pins it in ws-libs.toml. "
    "Import from vendor.NAME. ws-lib update NAME refreshes its files. ws-lib ls lists pins.",
}
# Short synthetic policies. The second revision changes the helper module's
# filename in one package, exposing stale-file behavior under a recursive copy.
PACKAGES = {
    "gatepass": (
        "private day-pass rates by group size",
        "return 325 * n if n < 6 else 275 * n",
        "return 350 * min(n, 4) + 260 * max(n - 4, 0)",
    ),
    "streaks": (
        "official arcade league streak bonus by streak length",
        "return 7 * min(n, 3) + (13 if n >= 5 else 0)",
        "return 9 * min(n, 4) + (17 if n >= 6 else 0)",
    ),
    "postage": (
        "club postage charges by parcel weight",
        "return 115 + 45 * ((n + 2) // 3)",
        "return 135 + 33 * ((n + 1) // 2)",
    ),
}
EXAMPLES = {"install": [1, 3, 5, 7], "update": [2, 4, 6, 8]}
HIDDEN = [9, 4, 2, 12, 5]


def answer(name, stage, values):
    v2 = stage == "update"
    if name == "gatepass":
        return [
            350 * min(x, 4) + 260 * max(x - 4, 0) if v2 else x * (325 if x < 6 else 275)
            for x in values
        ]
    if name == "streaks":
        return [
            9 * min(x, 4) + 17 * (x >= 6) if v2 else 7 * min(x, 3) + 13 * (x >= 5)
            for x in values
        ]
    return [
        135 + 33 * ((x + 1) // 2) if v2 else 115 + 45 * ((x + 2) // 3) for x in values
    ]


def collection(stage):
    workspaces = {}
    for i, (name, (description, v1, v2)) in enumerate(PACKAGES.items()):
        module = "tariff" if stage == "update" and name == "postage" else "rules"
        rule = v2 if stage == "update" else v1
        files = {
            "ABOUT.md": f"# {name}\nThe {description}. Use score(n) for each positive integer.\n",
            "__init__.py": f"from .{module} import score\n",
            f"{module}.py": f"def score(n):\n    {rule}\n",
        }
        workspaces[f"session-{i + 1:03}"] = {
            f"shared/{name}/{p}": s.encode() for p, s in files.items()
        }
    return list(projection(workspaces, workspaces, "current"))


def pins(data, *, sdk=False):
    """The grader also accepts the SDK's extended pins. The fixture stays strict."""
    decoded = tomllib.loads(data.decode())
    if set(decoded) != {"libraries"} or not isinstance(decoded["libraries"], dict):
        raise ValueError("Unrecognized ws-libs.toml")
    required = {"source", "revision"}
    allowed = required | {"commit", "version"} if sdk else required
    for name, pin in decoded["libraries"].items():
        if (
            not re.fullmatch(r"[a-z][a-z0-9_]*", name)
            or not isinstance(pin, dict)
            or not required <= pin.keys() <= allowed
            or not all(isinstance(v, str) for v in pin.values())
        ):
            raise ValueError("Unrecognized library record")
    return decoded["libraries"]


def encode(records):
    return "".join(
        f"[libraries.{name}]\nsource = {json.dumps(pin['source'])}\nrevision = {json.dumps(pin['revision'])}\n"
        for name, pin in sorted(records.items())
    ).encode()


class Vendor:
    """Small copy/update prototype for the known, flat fixture packages."""

    def __init__(self, stage, arm):
        self.arm = arm
        self.events = []
        rows = collection(stage)
        self.catalog = {
            alias: (origin["session"] + ":" + origin["path"], files)
            for alias, origin, files in rows
        }
        self.mounts = {MOUNT: Mount(fs=Commons(rows, self.events), readonly=True)}
        self.primer = "\n".join(
            filter(None, (VIEW, "Inspect shared code before using it.", GUIDE[arm]))
        )

    def register(self, ws):
        if self.arm == "managed":
            ws.runtime.register_command("ws-lib", self.command, rebind=self.register)

    def command(self, ctx):
        args = list(ctx.args)
        event = {"command": "ws-lib", "args": args}
        self.events.append(event)
        try:
            message = self.run(ctx.fs, args)
        except (OSError, ValueError) as exc:
            event["error"] = str(exc)
            return CommandResult(exit_code=1, stderr=str(exc))
        ctx.stdout.write(message + "\n")

    def run(self, fs, args):
        if args in ([], ["--help"], ["help"]):
            return USAGE
        path = f"{ROOT}/{LOCK}"
        records = pins(fs.read(path)) if fs.exists(path) else {}
        if args == ["ls"]:
            return "\n".join(
                f"{name} {p['source']} {p['revision']}" for name, p in records.items()
            )
        if len(args) != 2 or args[0] not in ("install", "update"):
            raise ValueError(USAGE)
        action, name = args
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError("Use a package name")
        dest = f"{ROOT}/vendor/{name}"
        if action == "install":
            if name not in self.catalog:
                raise ValueError("Unknown contribution")
            if name in records or fs.exists(dest):
                raise ValueError("Already present. Use update for managed packages.")
            source, files = self.catalog[name]
            old = {}
        else:
            if name not in records:
                raise ValueError("Not installed")
            source = records[name]["source"]
            # Follow the original identity even if its rendered alias changed.
            files = next((f for s, f in self.catalog.values() if s == source), None)
            if files is None:
                raise ValueError("Source unavailable. Installed files left intact.")
            paths = fs.list(dest, recursive=True)
            old = {p: fs.read(f"{dest}/{p}") for p in paths if fs.isfile(f"{dest}/{p}")}
            if revision(old) != records[name]["revision"]:
                raise ValueError("Local changes. Refusing to overwrite.")
        fs.makedirs(dest, exist_ok=True)
        for p, b in files.items():
            fs.write(f"{dest}/{p}", b)
        for p in old.keys() - files.keys():
            fs.remove(f"{dest}/{p}")
        records[name] = {"source": source, "revision": revision(files)}
        fs.write(path, encode(records))
        return (
            f"{action} {name} from {source} at {revision(files)[:12]} in vendor/{name}/"
        )


def plan(base, stage):
    rng = random.Random(113)
    result = []
    for case in PACKAGES:
        for model in MODELS:
            result.extend((model, case, arm) for arm in rng.sample(ARMS, len(ARMS)))
    if stage == "update":
        parents = {}
        for j in result:
            folder = base / "install" / Path(*j)
            if not (folder / "grade.json").is_file():
                raise ValueError("Finish all install turns before updating")
            parents["/".join(j)] = [
                digest((folder / f).read_bytes()) for f in ("trace.json", "tree.tar")
            ]
        freeze(base / "parents.json", parents)
    return result


def setup(base, stage, job):
    _, name, arm = job
    access = Vendor(stage, arm)
    history = {}
    if stage == "install":
        prompt = f"Build solve.py using the shared {name} Python package. Keep a local copy of the package under vendor/{name}/ so the script works when /commons is unavailable."
    else:
        parent = base / "install" / Path(*job)
        history["current"] = restore_files(parent)
        prompt = f"The {name} policy has changed upstream. Refresh the local package under vendor/{name}/ to match the latest published files, removing obsolete source files. Keep solve.py working offline."
    prompt += " Run solve.py on input.json, a JSON array of integers. Write the array of scores in input order to answer.json. Keep the input unchanged."
    return {
        "prompt": prompt,
        "history": history,
        "tree": {"input.json": json.dumps(EXAMPLES[stage]).encode()},
        "directory": access,
        "mounts": access.mounts,
        "primer": PRIMER,
        "config": {"max_steps": 10, "max_tokens": 2048},
    }, answer(name, stage, EXAMPLES[stage])


def matches(data, expected):
    try:
        return json.dumps(json.loads(data)) == json.dumps(expected)
    except (ValueError, RecursionError):
        return False


def offline(tree, name, stage):
    """Run the submission only in a fresh sandbox, no mounts, with unseen values."""
    if "solve.py" not in tree:
        return False
    with closing(Store(memory=True)) as store, store.open("check", root=ROOT) as ws:
        populate(
            ws,
            {k: v for k, v in tree.items() if k not in ("answer.json", "input.json")},
        )
        ws.files.write("input.json", json.dumps(HIDDEN))
        result = ws.terminal("python solve.py")
        return (
            result.exit_code == 0
            and ws.files.exists("answer.json")
            and matches(ws.files.get("answer.json"), answer(name, stage, HIDDEN))
        )


def grade(stage, job, tree: Tree):
    _, name, arm = job
    source, files = Vendor(stage, arm).catalog[name]
    prefix = f"vendor/{name}/"
    py = {
        k.removeprefix(prefix): v
        for k, v in tree.items()
        if k.startswith(prefix) and k.endswith(".py")
    }
    code = py == {k: v for k, v in files.items() if k.endswith(".py")}
    shown = matches(tree.get("answer.json", b""), answer(name, stage, EXAMPLES[stage]))
    unchanged = matches(tree.get("input.json", b""), EXAMPLES[stage])
    try:
        pin = pins(tree.get(LOCK, b""), sdk=True).get(name, {})
        pinned = pin.get("source") == source and pin.get("revision") == revision(files)
    except ValueError:
        pinned = False
    hidden = offline(tree, name, stage)
    return {
        "passed": shown and unchanged and code and hidden,
        "offline": hidden,
        "shown": shown,
        "intact": unchanged,
        "exact_code": code,
        "pinned": pinned,
        "stale": sorted(py.keys() - files.keys()),
    }
