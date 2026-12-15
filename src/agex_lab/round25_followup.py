"""Secondary diagnostic for the single missed offer, outside the primary score."""

import argparse
import fcntl
from pathlib import Path

from .pilot import load
from .round24 import turn
from .round25 import OFFER, run


def recover(base, source, *, live):
    run(base, source, [], live)
    with (base / ".run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        root = base / "sonnet/offer"
        initial = load(root / "dashboard/build/browser.json")
        if initial["live"] or not initial["initial"]["unavailable"]:
            raise ValueError("Expected the original blocked dashboard")
        if load(root / "inventory/build/audit25.json")["available"]:
            raise ValueError("Expected the missing Inventory service")
        if any(r["reserved"] for r in load(base / "ledger.json")):
            raise ValueError("Unsettled model usage")
        turn(base, "sonnet/offer/inventory/natural", live, guide=OFFER, organic=True)
        turn(base, "sonnet/offer/dashboard/natural", live, organic=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    recover(args.base, args.source, live=args.live)
