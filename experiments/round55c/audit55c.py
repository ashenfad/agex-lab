"""Separate virtual command executions from mentions and failed imports."""

import argparse
import csv
import json
from pathlib import Path

from audit55b import audit_pairs
from run55c import GRANTS, protocol

from agex_lab.pilot import load


def commands(events, arm):
    assert arm in GRANTS
    assert all(e["command"] in GRANTS[arm] or e["status"] is None for e in events)
    assert not events or arm == "after"
    successes = [e["command"] for e in events if e["status"] == 0]
    return {
        "dispatches": len(events),
        "curl_ok": successes.count("ws-curl"),
        "reset_ok": successes.count("ws-env"),
        "dispatch_errors": len(events) - len(successes),
    }


def audit(base, partial=False, reference=None):
    config = load(base / "protocol.json")
    assert config == json.loads(json.dumps(protocol(config["live"], config["parent"])))
    rows = audit_pairs(base, config, {"run_python"}, partial)
    for row in rows:
        path = [row[k] for k in ("model", "task", "repeat", "arm")]
        folder = base.joinpath(*path)
        events = load(folder / "result.json")["dispatches"]
        row.update(commands(events, row["arm"]))
        inputs = load(folder / "owner/input.json")
        desc = inputs["tools"]["run_python"]
        assert ("subprocess.run" in desc) == (row["arm"] == "after")
        if reference is not None and row["arm"] == "before":
            assert config["parent"] == load(reference / "protocol.json")["parent"]
            assert inputs == load(
                reference.joinpath(*path[:3], "after", "owner", "input.json")
            )
        if not config["live"]:
            assert all(
                row[k] for k in ("test_sequence", "live_ok", "preview_ok", "app_intact")
            )
            if row["task"] == "reset" and row["arm"] == "after":
                assert (row["curl_ok"], row["reset_ok"], row["dispatch_errors"]) == (
                    2,
                    1,
                    0,
                )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("--reference", type=Path)
    p.add_argument("--csv", type=Path)
    args = p.parse_args()
    rows = audit(args.base, reference=args.reference)
    if args.csv:
        with args.csv.open("w") as f:
            out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            out.writeheader()
            out.writerows(rows)
    print(
        len(rows),
        "trials",
        sum(r["calls"] for r in rows),
        "calls",
        sum(r["usd"] for r in rows),
        "USD",
    )
