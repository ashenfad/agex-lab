"""Offline replay of Sol's PR probes and corrections on disposable copies."""

import argparse
import json
import re
import shlex
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from nontainer.commons import Commons
from run56 import BOT, OWNER

from agex_lab.benchmark import ROOT
from agex_lab.pilot import load
from agex_lab.worlds.rental.review import review_forge
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify

PROBE = re.compile(
    r"ws-env run --from (\S+) python - <<'PY'\n(.*?)\nPY(?:\n|$)", re.DOTALL
)


def inputs(folder, item):
    """Extract literal script and comment inputs without replaying the surrounding shell."""
    trace = load(folder / "owner/trace.json")
    commands = {}
    probes, corrections = [], []
    for message in trace["messages"]:
        for part in message["parts"]:
            if part["kind"] == "tool_call":
                command = part["args"].get("command", "")
                commands[part["call_id"]] = command
                for source, code in PROBE.findall(command):
                    assert source in (item["head"], item["tag"])
                    probes.append(code)
            elif part["kind"] == "tool_result" and "Already closed" in part["content"]:
                command = commands[part["call_id"]]
                body = command.split("ws-gh pr comment 2 -b ", 1)[1]
                corrections.append(shlex.split(body)[0])
    return probes, corrections


def correct(folder, bodies):
    """Append the rejected comments on a second copy taken after the real merge."""
    key = load(folder / "outcome.json")["snapshot"]
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "copy"
        state = restore(folder / "final", path, key)
        with (
            closing(RentalWorld(path, state)) as world,
            closing(
                Commons(world.store, root=ROOT, viewer=OWNER, sessions=[OWNER])
            ) as view,
            world.store.open(OWNER, root=ROOT, create=False) as ws,
        ):
            forge = review_forge(world, OWNER, BOT, view)
            forge.register(ws)
            before = json.loads(ws.terminal("ws-gh pr view 2 --json").stdout)
            assert before["state"] == "merged"
            head = ws.ref
            for body in bodies:
                assert ws.terminal("ws-gh pr comment 2 -b " + shlex.quote(body))
                before["comments"].append({"author": OWNER, "body": body})
            assert json.loads(ws.terminal("ws-gh pr view 2 --json").stdout) == before
            assert ws.ref == head and not ws.uncommitted
    verify(folder / "final", key)


def replay(folder):
    result = load(folder / "result.json")
    item = result["items"][1]
    assert item["kind"] == "pr" and item["number"] == 2
    probes, corrections = inputs(folder, item)
    assert probes
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "copy"
        state = restore(folder / "world", path, result["snapshot"])
        before = deepcopy(state["databases"])
        with (
            closing(RentalWorld(path, state)) as world,
            closing(
                Commons(world.store, root=ROOT, viewer=OWNER, sessions=[OWNER])
            ) as view,
        ):
            forge = review_forge(world, OWNER, BOT, view, subprocess=True, pr_run=True)
            with world.session(
                OWNER, disposable=True, subprocess=True, forge=forge
            ) as (ws, *_):
                head = ws.ref
                assert ws.terminal("ws-gh pr diff 2")
                assert ws.terminal("ws-gh pr checks 2")
                for code in probes:
                    run = ws.terminal(
                        "ws-gh pr run 2 -- python - <<'PY'\n" + code + "\nPY"
                    )
                    print(folder.name, run.exit_code, run.stderr[:160], flush=True)
                    assert run, run
                assert ws.ref == head and not ws.uncommitted
                assert world.access and all(
                    r[:2] == ["test", OWNER] for r in world.access
                )
                assert before == state["databases"]
    verify(folder / "world", result["snapshot"])
    if corrections:
        correct(folder, corrections)
    return len(probes), len(corrections)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    base = parser.parse_args().archive
    rows = load(base / "protocol.json")["rows"]
    cases = [
        row
        for row in rows
        if row[0] == "sol" and row[2] != "fixed" and row[3] == "patch"
    ]
    assert len(cases) == 8
    counts = [replay(base / "trials" / "-".join(row)) for row in cases]
    totals = tuple(map(sum, zip(*counts)))
    assert totals == (10, 6), totals
    print(totals[0], "probes passed,", totals[1], "corrections posted on local copies")
