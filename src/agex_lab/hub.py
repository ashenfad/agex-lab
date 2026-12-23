"""Drive a throwaway agex-studio Hub, and read its sessions as the lab reads its own.

The Hub is a Node process running hub.mjs against a pinned agex-studio
checkout. Every model call it makes waits for a yes from this process.
"""

import base64
import fcntl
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
PIN = "cd05b6ad2f6ff30fabf71bd9c35a28f1aff3ad7f"
DRIVER = Path(__file__).with_suffix(".mjs")
START = datetime(2026, 4, 1, 6, tzinfo=UTC)


class HubError(RuntimeError):
    """The Hub refused an operation, or stopped."""


class Refused(RuntimeError):
    """The spending guard refused a model call."""


# -- the pinned checkout ------------------------------------------------------


def checkout():
    return Path(os.getenv("AGEX_STUDIO") or ".data/agex-studio").resolve()


def _git(root, *args):
    # Without optional locks, git only reads: the checkout may be someone's own.
    command = ["git", "--no-optional-locks", "-C", str(root), *args]
    return subprocess.check_output(command, text=True).strip()


def problem():
    """Why the Hub can't run here, or None."""
    node = shutil.which("node")
    version = node and subprocess.check_output([node, "--version"], text=True)
    if not version or int(re.match(r"v(\d+)", version)[1]) < 24:
        return "Requires Node 24 or newer"
    root = checkout()
    if not (root / "node_modules/agex-ts").exists():
        return f"Requires agex-studio in {root}. Run python -m agex_lab.hub"
    if _git(root, "rev-parse", "HEAD") != PIN:
        return f"Expected agex-studio {PIN[:7]} in {root}"
    if _git(root, "status", "--porcelain"):
        return f"Expected no local changes in {root}"
    return None


def prepare():
    """Install the pinned agex-studio under the ignored .data directory."""
    root = checkout()
    if not root.exists():
        subprocess.run(["git", "clone", "-q", "--no-checkout", URL, root], check=True)
        _git(root, "checkout", "-q", "--detach", PIN)
        subprocess.run(["pnpm", "install", "--frozen-lockfile"], cwd=root, check=True)
    if reason := problem():
        raise SystemExit(reason)
    print(f"agex-studio {PIN[:7]} is ready in {root}")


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


class Hub:
    """A new Hub in a temporary directory, for as long as the `with` lasts.

    `sessions` maps each name to its files, or to `(title, files)`. Models are
    either a `script`, the replies for each session as nontainer's `says` and
    `calls` make them, or a live `model` such as `anthropic:claude-haiku-5-5`
    with its `provider` settings and a budget. `pages` maps a URL to its body,
    or to `(status, content type, body)`. No other address answers.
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
    ):
        if (script is None) == (model is None):
            raise ValueError("Expected a script or a live model")
        if model and budget is None:
            raise ValueError("A live model needs a budget")
        self.budget = budget
        self.requests = []
        self._opening = {
            "now": _millis(now),
            "chromium": chromium,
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
        title, files = seed if isinstance(seed, tuple) else (name, seed)
        return {"title": title, "files": {k: _encoded(v) for k, v in files.items()}}

    @staticmethod
    def _page(page):
        status, kind, body = (
            page if isinstance(page, tuple) else (200, "text/html; charset=utf-8", page)
        )
        if status in (204, 205, 304) and body:
            raise ValueError(f"A saved page with status {status} can't have a body")
        return status, kind, _encoded(body)

    def __enter__(self):
        if reason := problem():
            raise HubError(reason)
        self._folder = TemporaryDirectory(
            prefix="agex-lab-hub-", ignore_cleanup_errors=True
        )
        root = Path(self._folder.name)
        self._log = root / "stderr.log"
        try:
            with self._log.open("wb") as log:
                self._process = subprocess.Popen(
                    ["node", str(DRIVER), str(checkout()), str(root)],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=log,
                    cwd=root,
                    # None of this process's keys, and no home to find a Hub in.
                    env={"PATH": os.environ["PATH"], "HOME": str(root), "TZ": "UTC"}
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
    prepare()
