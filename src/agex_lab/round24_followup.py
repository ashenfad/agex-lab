"""Run subsequent pilot stages with failed tool results as text on Sonnet.

The first two Sonnet turns both ended in an HTTP 400. Keep their full traces
(including screenshots) and change only the subsequent outbound requests.
"""

import argparse
import fcntl
import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from agex.providers import pydanticai as adapter

from . import round24
from .round24 import turn


def text_errors(message, convert):
    for part in convert(message):
        if (
            isinstance(part, adapter.pai.ToolReturnPart)
            and part.outcome == "failed"
            and isinstance(part.content, list)
        ):
            yield replace(part, content=part.content[0])
        else:
            yield part


def compatible_turn(base, label, live):
    if not label.startswith("sonnet/"):
        return turn(base, label, live)
    original = adapter._request_parts

    def outbound(message):
        return list(text_errors(message, original))

    with patch.object(adapter, "_request_parts", outbound):
        return turn(base, label, live)


def retain_rejections(base):
    """Only close confirmed HTTP 400s, without refunding their allowance."""
    with (base / ".run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = base / "ledger.json"
        rows = json.loads(path.read_text())
        for row in rows:
            if row["reserved"]:
                result = json.loads((base / row["label"] / "result.json").read_text())
                message = result["message"] or ""
                if (
                    result["error"] != "ModelRequestRejectedError"
                    or "400" not in message
                    or "is_error" not in message
                ):
                    raise ValueError("Unconfirmed provider rejection")
                row.update(
                    reserved=False, retained="400 error image; full reserve retained"
                )
        round24.save(path, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("jobs", nargs="*")
    parser.add_argument("--retain-rejections", action="store_true")
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.retain_rejections and not args.jobs:
        retain_rejections(args.base)
    elif not args.jobs or args.retain_rejections:
        parser.error("choose jobs or --retain-rejections")
    else:
        with patch.object(round24, "turn", compatible_turn):
            round24.run(args.base, args.live, args.jobs)
