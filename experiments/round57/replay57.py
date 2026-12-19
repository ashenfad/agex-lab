"""Exploratory check of the owners' independent Python probes against known faults."""

import argparse
import csv
import re
import shlex
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import offers
from audit57 import commands
from fixture import LESSONS, OWNER, files
from run56 import HANDLER
from run57 import stages

from agex_lab.pilot import load
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def extract(command):
    # Capture only the literal Python text. Never run the surrounding shell.
    result = re.search(r"ws-gh pr run (\d+) -- python (.*)", command, re.DOTALL)
    if not result:
        return None
    args = result[2]
    if args.startswith("-c "):
        flag, code = shlex.split(args)
        assert flag == "-c" and "$" not in code
    else:
        match = re.match(r"- <<'PY'\n(.*?)\nPY(?:\n|$)", args, re.DOTALL)
        assert match
        code = match[1]
    return int(result[1]), code


def compare(src, key, case, code):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "copy"
        state = restore(src, path, key)
        with (
            closing(RentalWorld(path, state)) as world,
            world.session(OWNER, disposable=True, subprocess=True) as (ws, *_),
        ):
            results = {}
            for label, handler in [
                ("reference", LESSONS),
                ("original", files(case)[HANDLER]),
                ("partial", offers.handler(case, True)),
            ]:
                ws.files.write(HANDLER, handler)
                ws.commit()
                out = ws.terminal("ws-env run python - <<'PY'\n" + code + "\nPY")
                assert out or "AssertionError" in out.stderr + out.stdout, out
                results[label] = bool(out)
            assert all(r[:2] == ["test", OWNER] for r in world.access)
    verify(src, key)
    return results


def replay(base):
    config = load(base / "protocol.json")
    for row in config["rows"]:
        model, case, rep, _ = row
        first, owner, *_ = stages(base, row, "probe")
        submitted = load(first / "result.json")["items"]
        trace = load(owner / "owner/trace.json")
        for index, _, cmd, _, error in commands(trace["messages"]):
            probe = extract(cmd)
            if not probe:
                continue
            number, code = probe
            assert not error and submitted[number - 1]["kind"] == "pr"
            outcomes = compare(
                base / "starts" / case, config["states"][case], case, code
            )
            yield {
                "model": model,
                "case": case,
                "repeat": rep,
                "message": index,
                **outcomes,
            }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    rows = list(replay(args.base))
    for row in rows:
        print(row)
    if args.csv:
        with args.csv.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
