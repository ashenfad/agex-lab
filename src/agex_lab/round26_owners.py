"""Create the private applications and optional project notes for Round 26."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import ModelStep, ToolCall, says

from .commons import protocol
from .ergonomics import EXTRA, sdk
from .interfaces import freeze
from .pilot import load
from .round24 import RESERVE, TARGET, turn
from .workplace import OWNERS, REFERENCE
from .workplace_trial import LIMITS

GUIDE = (
    "When you build a substantial app that could be useful to other projects, "
    "leave a short shared/NAME/ABOUT.md describing what the app does, which data "
    "it manages and what others could ask this session for. A note alone is enough. "
    "Keep records and private details out. Do not expose a service or package unless "
    "asked. Skip private and standalone one-off projects."
)
ORDER = (
    "sol/staffing",
    "sonnet/inventory",
    "sol/inventory",
    "sonnet/staffing",
    "sol/journal",
    "sonnet/game",
    "sonnet/journal",
    "sol/game",
)


@contextmanager
def locked(base, live):
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            base / "manifest.json",
            {
                "models": EXTRA,
                "limits": LIMITS,
                "live": live,
                "agex": version("agex"),
                "nontainer": version("nontainer"),
                "sdk": sdk(),
                "budget": TARGET,
                "reserve": RESERVE,
                "code": protocol(
                    [
                        "round26_owners",
                        "round24",
                        "native_workplace",
                        "workplace",
                        "sharing",
                        "runner",
                        "workplace_trial",
                    ]
                ),
            },
        )
        if (base / "ledger.json").exists() and any(
            r["reserved"] for r in load(base / "ledger.json")
        ):
            raise ValueError("Unsettled usage")
        yield


def owner_turn(base, label, live, *, guide, override=None):
    """Give the offline rehearsal a working importer and a note to discover."""
    _, _, role, stage = label.split("/")
    if live or role not in OWNERS:
        return turn(base, label, live, guide=guide, override=override)
    path, content = (
        ("app/api/records.py", REFERENCE.decode())
        if stage == "build"
        else (f"shared/{role}/ABOUT.md", f"Rental counter {role} app.")
    )
    write = ToolCall(name="file_write", args={"path": path, "content": content})
    provider = ScriptedProvider([ModelStep(tool_calls=(write,)), says("ok")])
    with patch("agex_lab.round24.ScriptedProvider", return_value=provider):
        return turn(base, label, False, guide=guide, override=override)


def build(base, live=False):
    with (
        locked(base, live),
        ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as pool,
    ):
        futures = []
        for item in ORDER:
            model, role = item.split("/")
            label = f"{model}/owner/{role}/build"
            if (base / label / "result.json").exists():
                continue
            futures.append(pool.submit(owner_turn, base, label, live, guide=GUIDE))
        for f in futures:
            f.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    build(args.base, args.live)
