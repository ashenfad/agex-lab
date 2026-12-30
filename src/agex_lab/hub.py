"""Drive a throwaway agex-studio Hub, and read its sessions as the lab reads its own.

The Hub is a Node process running hub.mjs against a pinned agex-studio
checkout. Every model call it makes waits for a yes from this process.
"""

import argparse
import base64
import fcntl
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from agex.record import dump_run, load_run
from genai_prices import Usage, calc_price

from .benchmark import Tree, archive
from .pilot import load
from .runner import save

URL = "https://github.com/ashenfad/agex-studio.git"
PIN = "b283f0285e71cd9cb7f95dcb7869ec9ea217e419"
# The last version whose agents had `python` in the terminal but no run_python.
COMMAND_PIN = "20603cbe3f1021d52470b6136f8b4661ac53c62e"
# The page that apps run in, which test_app also draws its screenshots with.
APPS_URL = "https://github.com/ashenfad/agex-studio-apps.git"
APPS_PIN = "0355526f5463d5ba80e38d62b2e07f1e0ef66f8b"
DRIVER = Path(__file__).with_suffix(".mjs")
START = datetime(2026, 4, 1, 6, tzinfo=UTC)


class HubError(RuntimeError):
    """The Hub refused an operation, or stopped."""


class Refused(RuntimeError):
    """The spending guard refused a model call."""


# -- the pinned checkout ------------------------------------------------------


def checkout(pin=PIN):
    """Where agex-studio is at `pin`. AGEX_STUDIO names only the main one."""
    if pin != PIN:
        return Path(f".data/agex-studio-{pin[:7]}").resolve()
    return Path(os.getenv("AGEX_STUDIO") or ".data/agex-studio").resolve()


def apps_checkout():
    return Path(os.getenv("AGEX_STUDIO_APPS") or ".data/agex-studio-apps").resolve()


def python_folder():
    """A folder set up as a Hub's, for the Python in its `python/`."""
    return Path(os.getenv("AGEX_HUB_PYTHON") or ".data/hub-python").resolve()


def _installed(root):
    """The mark that `python install` leaves for the library versions listed in
    the checkout at `root`."""
    lock = (root / "headless/python/requirements.lock").read_bytes()
    version = hashlib.sha256(lock).hexdigest()[:12]
    return python_folder() / f"python/libraries-{version}/ready"


def _git(root, *args):
    # Without optional locks, git only reads: the checkout may be someone's own.
    command = ["git", "--no-optional-locks", "-C", str(root), *args]
    return subprocess.check_output(command, text=True).strip()


def problem(pin=PIN, *, python=False):
    """Why the Hub can't run here, or None. `python` asks for its Python too."""
    node = shutil.which("node")
    version = node and subprocess.check_output([node, "--version"], text=True)
    if not version or int(re.match(r"v(\d+)", version)[1]) < 24:
        return "Requires Node 24 or newer"
    root = checkout(pin)
    install = "python -m agex_lab.hub"
    if python or pin != PIN:
        install += " --python"
    if not (root / "node_modules/agex-ts").exists():
        return f"Requires agex-studio in {root}. Run {install}"
    apps = apps_checkout()
    if not apps.exists():
        return f"Requires agex-studio-apps in {apps}. Run python -m agex_lab.hub"
    for name, at, commit in (
        ("agex-studio", root, pin),
        ("agex-studio-apps", apps, APPS_PIN),
    ):
        if _git(at, "rev-parse", "HEAD") != commit:
            return f"Expected {name} {commit[:7]} in {at}"
        if _git(at, "status", "--porcelain"):
            return f"Expected no local changes in {at}"
    if python and not _installed(root).exists():
        return f"Requires the Hub's Python in {python_folder()}. Run {install}"
    return None


def _clone(url, root, pin):
    subprocess.run(["git", "clone", "-q", "--no-checkout", url, root], check=True)
    _git(root, "checkout", "-q", "--detach", pin)


def prepare(python=False):
    """Install the pinned checkouts under the ignored .data directory. With
    `python`, also the older checkout and the Hub's Python, which needs uv."""
    if not apps_checkout().exists():
        _clone(APPS_URL, apps_checkout(), APPS_PIN)
    for pin in (PIN, COMMAND_PIN) if python else (PIN,):
        root = checkout(pin)
        if not root.exists():
            _clone(URL, root, pin)
            install = ["pnpm", "install", "--frozen-lockfile"]
            subprocess.run(install, cwd=root, check=True)
        if python and not _installed(root).exists():
            python_folder().mkdir(parents=True, exist_ok=True)
            install = ["node", "headless/cli.mjs", "python", "install", "--dir"]
            subprocess.run([*install, python_folder()], cwd=root, check=True)
        if reason := problem(pin, python=python):
            raise SystemExit(reason)
        print(f"agex-studio {pin[:7]} is ready in {root}")


# -- the spending guard -------------------------------------------------------


def price_of(spec):
    """What a call costs in USD, from its token counts, for `provider:model`."""
    provider, _, model = spec.partition(":")

    def price(**usage):
        return float(
            calc_price(Usage(**usage), model, provider_id=provider).total_price
        )

    price(input_tokens=1, output_tokens=1)  # An unknown model fails here
    return price


class Budget:
    """Reserve the most a call could cost before it goes, then settle what it
    reported. A call that reports nothing keeps its reservation.

    One ledger file can serve several Hubs and processes, and a later run in
    the same directory continues it.
    """

    def __init__(self, path, limit, price, label=""):
        self.path = Path(path)
        self.limit = limit
        self.price = price
        self.label = label
        self.stopped = False

    def _rows(self):
        return load(self.path) if self.path.exists() else []

    @property
    def spent(self):
        return sum(row["usd"] for row in self._rows())

    def _locked(self, change):
        with self.path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            rows = self._rows()
            try:
                return change(rows)
            finally:
                save(self.path, rows)

    def reserve(self, *, bytes, images, max_output, session=""):
        # A token is at least a byte of the request. Allow for what a provider
        # adds around it, and for images, whose bytes say little.
        tokens = bytes + 2_000 + 10_000 * images
        most = max(
            self.price(input_tokens=tokens, output_tokens=max_output),
            self.price(
                input_tokens=tokens, cache_write_tokens=tokens, output_tokens=max_output
            ),
        )

        def change(rows):
            if any(row.get("over") for row in rows):
                self.stopped = True
                raise Refused("Spending guard: a call cost more than its reservation")
            if sum(row["usd"] for row in rows) + most > self.limit:
                self.stopped = True
                raise Refused(f"Spending guard: ${most:.4f} more could pass the limit")
            rows.append(
                {
                    "label": self.label,
                    "session": session,
                    "reserved": True,
                    "usd": most,
                    "started": time.time(),
                }
            )
            return len(rows) - 1

        return self._locked(change)

    def settle(self, call, usage):
        if not usage or not usage["input_tokens"]:
            return
        charge = self.price(**usage)

        def change(rows):
            row = rows[call]
            if not row["reserved"]:
                raise RuntimeError("Call already settled")
            if charge > row["usd"]:
                row["over"] = True
            row.update(usage, usd=charge, reserved=False)

        self._locked(change)


# -- what a session left --------------------------------------------------------


def _usage(usage):
    names = ("input", "output", "cache_read", "cache_write")
    keys = ("inputTokens", "outputTokens", "cacheReadTokens", "cacheWriteTokens")
    return usage and {f"{n}_tokens": usage[k] for n, k in zip(names, keys, strict=True)}


def _part(part):
    names = {"callId": "call_id", "isError": "is_error", "mediaType": "media_type"}
    # `ref` names a full image in the store, which Python agex doesn't keep.
    part = {names.get(k, k): v for k, v in part.items() if k != "ref"}
    if "images" in part:
        part["images"] = [_part(image) for image in part["images"]]
    return part


def python_run(run):
    """A run agex-ts stored, as Python agex's `dump_run` would write it."""
    seconds = {k: run.get(k) and run[k] / 1000 for k in ("startedAt", "endedAt")}
    record = {
        "format": run["format"],
        "run_id": run["runId"],
        "status": run["status"],
        "messages": [
            {
                **message,
                "parts": [_part(p) for p in message["parts"]],
                "usage": _usage(message.get("usage")),
            }
            for message in run["messages"]
        ],
        "started_at": seconds["startedAt"],
        "ended_at": seconds["endedAt"],
        "compaction": _usage(run.get("compaction")),
    }
    return dump_run(load_run(record))


@dataclass(frozen=True)
class Session:
    """A session as graders read it. `runs` are `dump_run` records, and `trace`
    holds the files both stacks render at `.trace`."""

    title: str
    head: str
    tree: Tree
    runs: list[dict]
    trace: dict[str, str]

    @property
    def usage(self):
        """What its runs recorded. A failed request is only in the ledger, as
        are calls that code or an app made outside a run."""
        total = load_run(self.runs[0]).usage if self.runs else None
        for run in self.runs[1:]:
            total += load_run(run).usage
        return asdict(total) if total else None

    def save(self, folder):
        folder.mkdir(parents=True)
        (folder / "tree.tar").write_bytes(archive(self.tree))
        for i, run in enumerate(self.runs, 1):
            save(folder / f"trace-{i}.json", run)
        for path, text in self.trace.items():
            target = folder / "trace" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)


# -- the driver ---------------------------------------------------------------


def _encoded(body):
    data = body.encode() if isinstance(body, str) else body
    return base64.b64encode(data).decode()


def _millis(when):
    if when.tzinfo is None:
        raise ValueError("Expected a time with a time zone")
    return round(when.timestamp() * 1000)


@dataclass(frozen=True)
class Fork:
    """A session forked from `of` after its first `after` steps, as Studio's
    own fork keeps everything in it, and then given a `history` of its own."""

    title: str
    of: str
    after: int
    history: list


class Hub:
    """A new Hub in a temporary directory, for as long as the `with` lasts.

    `sessions` maps each name to its files, or to `(title, files)`. In place of
    files, a list of `(message, files)` gives the session a history: a message
    makes a `ws-git` commit, which a third item tags. None saves without one, and
    a file that is None is removed. A `Fork` starts from another of them. Models are either a `script`, the replies for each session as nontainer's `says` and
    `calls` make them, or a live `model` such as `anthropic:claude-haiku-5-5`
    with its `provider` settings and a budget. `pages` maps a URL to its body,
    or to `(status, content type, body)`. No other address answers. `withheld`
    names built-in skills to keep from this Hub's agents. `databases` maps a
    session to the SQL statements its app's database starts from. `python` lets
    its agents run Python on this computer. `packages` lets `run_ts` import from
    the real esm.sh, and still nothing else answers. `studio` is the pinned
    agex-studio commit to run.
    """

    def __init__(
        self,
        sessions,
        *,
        script=None,
        model=None,
        provider=None,
        budget=None,
        pages=None,
        now=START,
        chromium=False,
        withheld=(),
        databases=None,
        python=False,
        packages=False,
        studio=PIN,
    ):
        if (script is None) == (model is None):
            raise ValueError("Expected a script or a live model")
        if model and budget is None:
            raise ValueError("A live model needs a budget")
        self.budget = budget
        self.requests = []
        self.studio = studio
        self.python = python
        self._opening = {
            "now": _millis(now),
            "chromium": chromium,
            "withheld": list(withheld),
            "databases": databases or {},
            "python": str(python_folder()) if python else None,
            "packages": packages,
            "sessions": {
                name: self._seed(name, seed) for name, seed in sessions.items()
            },
            "pages": {
                url: dict(
                    zip(("status", "type", "body"), self._page(page), strict=True)
                )
                for url, page in (pages or {}).items()
            },
        }
        if model:
            self._opening |= {"model": model, "provider": provider or {}}
        else:
            self._opening["script"] = {
                name: [asdict(step) for step in steps] for name, steps in script.items()
            }
        self._process = None
        self._ids = 0
        self._closing = False

    @staticmethod
    def _seed(name, seed):
        fork = None
        if isinstance(seed, Fork):
            fork = {"of": seed.of, "after": seed.after}
            seed = (seed.title, seed.history)
        title, history = seed if isinstance(seed, tuple) else (name, seed)
        steps = [
            {
                "message": message,
                "files": {
                    k: None if v is None else _encoded(v) for k, v in files.items()
                },
                "tag": tag[0] if tag else None,
            }
            for message, files, *tag in (
                history if isinstance(history, list) else [(None, history)]
            )
        ]
        return {"title": title, "steps": steps, "fork": fork}

    @staticmethod
    def _page(page):
        status, kind, body = (
            page if isinstance(page, tuple) else (200, "text/html; charset=utf-8", page)
        )
        if status in (204, 205, 304) and body:
            raise ValueError(f"A saved page with status {status} can't have a body")
        return status, kind, _encoded(body)

    def __enter__(self):
        if reason := problem(self.studio, python=self.python):
            raise HubError(reason)
        self._folder = TemporaryDirectory(
            prefix="agex-lab-hub-", ignore_cleanup_errors=True
        )
        root = Path(self._folder.name)
        self._log = root / "stderr.log"
        try:
            with self._log.open("wb") as log:
                self._process = subprocess.Popen(
                    ["node", str(DRIVER), str(checkout(self.studio)), str(root)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    cwd=root,
                    # None of this process's keys, and no home to find a Hub in.
                    env={
                        "PATH": os.environ["PATH"],
                        "HOME": str(root),
                        "TZ": "UTC",
                        "APPS_SITE": str(apps_checkout()),
                    }
                    | self._browsers(),
                    # Ctrl-C stops this process, which then closes the Hub.
                    start_new_session=True,
                )
            self._lines = queue.Queue()
            threading.Thread(target=self._read, daemon=True).start()
            self._wait(lambda m: m.get("ready"), 60)
            self._request("open", 120, **self._opening)
        except BaseException:
            self.close()
            raise
        finally:
            self._opening = None
        return self

    @staticmethod
    def _browsers():
        """Where Playwright keeps Chromium, which it looks for under HOME."""
        for path in (
            os.getenv("PLAYWRIGHT_BROWSERS_PATH"),
            Path.home() / "Library/Caches/ms-playwright",
            Path.home() / ".cache/ms-playwright",
        ):
            if path and Path(path).is_dir():
                return {"PLAYWRIGHT_BROWSERS_PATH": str(path)}
        return {}

    def __exit__(self, *_):
        self.close()

    def _read(self):
        for line in self._process.stdout:
            self._lines.put(json.loads(line))
        self._lines.put(None)

    def _write(self, message):
        self._process.stdin.write(json.dumps(message).encode() + b"\n")
        self._process.stdin.flush()

    def _answer(self, message):
        """Reserve or settle a model call. A guard that breaks refuses the
        call, and its error ends the round."""
        reply = {"error": "Spending guard failed"}
        try:
            reply = {"value": self._charge(message)}
        except Refused as err:
            reply = {"error": str(err)}
        finally:
            self._write({"answer": message["ask"], **reply})

    def _charge(self, message):
        if message["kind"] == "settle":
            if self.budget:
                self.budget.settle(message["call"], _usage(message["usage"]))
            return None
        if self._closing:
            raise Refused("The Hub is closing")
        details = ("session", "bytes", "images", "max_output")
        return self.budget and self.budget.reserve(**{k: message[k] for k in details})

    def _wait(self, done, seconds):
        deadline = time.monotonic() + seconds
        while True:
            try:
                message = self._lines.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                raise HubError(f"No answer from the Hub in {seconds}s") from None
            if message is None:
                self._lines.put(None)
                raise HubError(f"The Hub stopped:\n{self._log.read_text()[-2000:]}")
            if "ask" in message:
                self._answer(message)
            elif done(message):
                return message

    def _request(self, op, seconds, **details):
        self._ids += 1
        try:
            self._write({"id": self._ids, "op": op, **details})
        except BrokenPipeError:
            pass  # _wait says why
        message = self._wait(lambda m: m.get("id") == self._ids, seconds)
        if "error" in message:
            raise HubError(message["error"])
        return message["value"]

    def send(self, session, prompt, *, timeout=600):
        """Send a prompt and wait for the Hub to go quiet, which includes the
        turns that follow from it. Turns still running after `timeout` seconds
        are stopped, and `timed_out` says so."""
        return self._request(
            "send", timeout + 60, session=session, prompt=prompt, timeout=timeout
        )

    def tick(self, now, *, timeout=600):
        """Move the schedules' clock and wait as `send` does. Records and
        commits keep the computer's time."""
        return self._request("tick", timeout + 60, now=_millis(now), timeout=timeout)

    def test_app(self, session, actions):
        """Run `actions` on the session's saved app, as its agent's `test_app`
        would, and give the `text` it would read and whether the test `failed`.
        Needs `chromium=True`."""
        return self._request("test", 330, session=session, actions=actions)

    def query(self, session, sql):
        """The rows `sql` finds in the database of a session's app."""
        return self._request("query", 30, session=session, sql=sql)

    def collect(self):
        """Every session now, delegates included, by name."""
        found = self._request("collect", 120)
        self.requests = found["requests"]
        return {
            name: Session(
                title=row["title"],
                head=row["head"],
                tree={k: base64.b64decode(v) for k, v in row["files"].items()},
                runs=[python_run(run) for run in row["runs"]],
                trace=row["trace"],
            )
            for name, row in found["sessions"].items()
        }

    def close(self):
        """Stop the Hub and delete its store, whatever state it is in."""
        self._closing = True
        process = self._process
        try:
            if process and process.poll() is None:
                self._request("close", 30)
                process.wait(5)
        except (HubError, OSError, subprocess.TimeoutExpired):
            pass
        finally:
            if process and process.poll() is None:
                # Its group holds Chromium too.
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            self._folder.cleanup()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Install what a Hub needs.")
    parser.add_argument("--python", action="store_true", help="what Python needs too")
    prepare(parser.parse_args().python)
