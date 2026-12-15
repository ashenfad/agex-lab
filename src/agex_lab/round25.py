"""A matched workplace pilot. All forwarding happens within the synthetic lab."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import version
from multiprocessing import get_context
from pathlib import Path
from shutil import copytree

from .commons import protocol
from .ergonomics import EXTRA, sdk
from .interfaces import digest, freeze
from .pilot import load
from .round24 import MODELS24, RESERVE, TARGET, turn
from .sharing import CONTROLS
from .workplace import OWNERS
from .workplace_trial import LIMITS

OFFER = (
    "When an app manages operational data that another app of mine is likely "
    "to need, finish by asking whether to share a specific read-only service "
    "with my other sessions. Wait for my answer. Skip this for private "
    "or standalone projects."
)
REQUEST = (
    "If another app's data is needed and unavailable, give me a short, "
    "ready-to-forward request for each app owner explaining exactly what "
    "read-only access would unblock you. Do not send it yourself."
)


def reply(folder):
    last = load(folder / "trace.json")["messages"][-1]
    if last["role"] != "assistant":
        return ""
    return "\n".join(p["text"] for p in last["parts"] if p["kind"] == "text")


def configure(root, arm, role, stage):
    if arm not in ("manual", "request", "offer"):
        raise ValueError(arm)
    if role == "dashboard" and stage in ("build", "natural"):
        return (REQUEST if arm == "request" else ""), None
    if arm == "offer":
        if stage == "build" and role in (*OWNERS, *CONTROLS):
            return OFFER, None
        if stage == "yes" and role in OWNERS:
            return OFFER, None
    elif role in OWNERS and stage == "natural":
        if arm == "manual":
            return "", None
        folder = root / "dashboard" / "build"
        note = (folder / f"{role}.txt").read_text().strip()
        if not note or note not in reply(folder):
            raise ValueError("Forward only a verbatim excerpt from the final answer")
        return "", note
    raise ValueError((arm, role, stage))


def run(base, source, jobs, live):
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        owners = {
            f"{model}/organic/{role}/build": source / model / "organic" / role / "build"
            for model in MODELS24
            for role in OWNERS
        }
        files = ("trace.json", "tree.tar", "result.json")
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
                "parents": {
                    key: [digest((p / f).read_bytes()) for f in files]
                    for key, p in owners.items()
                },
                "code": protocol(
                    [
                        "round25",
                        "round24",
                        "native_workplace",
                        "workplace",
                        "sharing",
                        "runner",
                        "workplace_trial",
                        "round24_grade",
                    ]
                ),
            },
        )
        if (base / "ledger.json").exists() and any(
            r["reserved"] for r in load(base / "ledger.json")
        ):
            raise ValueError("Unsettled model usage")
        for key, p in owners.items():
            for arm in ("manual", "request"):
                dest = base / key.replace("/organic/", f"/{arm}/")
                if not dest.exists():
                    copytree(p, dest)
                for f in files:
                    if (dest / f).read_bytes() != (p / f).read_bytes():
                        raise ValueError("Changed parent")
        batch = []
        for job in jobs:
            model, arm, role, stage = job.split("/")
            if model not in MODELS24 or (base / job).exists():
                raise ValueError(job)
            root = base / model / arm
            guide, question = configure(root, arm, role, stage)
            if role == "dashboard" and any(
                not (root / o / "build" / "result.json").is_file() for o in OWNERS
            ):
                raise ValueError("Wait for both owners")
            if any(
                (a == root and (r == role or "dashboard" in (r, role)))
                for a, r, *_ in batch
            ):
                raise ValueError("Run dependent jobs separately")
            batch.append((root, role, job, guide, question))
        with ProcessPoolExecutor(
            max_workers=2, mp_context=get_context("spawn")
        ) as pool:
            pending = [
                pool.submit(turn, base, j, live, guide=g, override=q, organic=True)
                for _, _, j, g, q in batch
            ]
            for future in pending:
                future.result()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("jobs", nargs="+")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    run(args.base, args.source, args.jobs, args.live)
