"""Replay the Round 52 failed imports and delegate probes offline, outside the frozen runner."""

import argparse
import re
import shlex
from collections import Counter
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

from nontainer import Ref, SessionsError
from nontainer.commons import Commons

from agex_lab.benchmark import ROOT
from agex_lab.pilot import load
from agex_lab.worlds.rental.review import review_forge
from agex_lab.worlds.rental.scenario import OWNERS
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify

REVIEWER = "night-owl"


def command(folder, event):
    argv = event["argv"]
    assert argv in (["ws-pytest", "-q"], ["python", "-"], ["python3", "-"]) or (
        len(argv) == 3 and argv[:2] == ["python", "-c"]
    )
    args = ["ws-env", "run", "--from", event["source"]]
    if event["copy_live"]:
        args.append("--copy-live")
    line = shlex.join([*args, "--", *argv])
    if argv[-1] != "-":
        return line
    # Only the reviewer trace has stdin. Drop outer pipes, cd and redirects
    # so a successful head/tail cannot hide the actual command's exit code.
    trace = load(folder / "review/trace.json")
    scripts = []
    for message in trace["messages"]:
        for part in message["parts"]:
            if part["kind"] != "tool_call":
                continue
            text = part["args"].get("command", "")
            if "from host import call" in text and event["source"] in text:
                match = re.search(
                    r"python3? - <<'(PY|EOF)'[^\n]*\n(.+?)\n\1$", text, re.DOTALL
                )
                if match:
                    scripts.append(match[2])
    (script,) = scripts
    return f"{line} <<'REPLAY'\n{script}\nREPLAY"


class ArchivedAnswer:
    """The live run's in-memory jobs are gone. Use its recorded PR ref as a fixture."""

    def __init__(self, folder):
        self.child = load(folder / "child.json")
        self.head = Ref.parse(load(folder / "offer-1.json")["head"])
        assert self.head.session == self.child["session"]

    def delegate_refs(self, name, *, parent, source):
        if (name, parent, source) != (self.head.session, REVIEWER, self.child["owner"]):
            raise SessionsError("Unexpected delegate")
        return None, self.head


def replay(folder, data, event, delegate):
    parent = folder.parent / "start"
    case = data["case"]
    owner = OWNERS["inventory" if case == "healthy" else case][0]
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "world"
        if delegate:
            # Only the final store has the offered commit. Restore original
            # resource data separately and never execute the later owner tree.
            copytree(folder / "world", dest)
            state = load(parent / "state.json")
            calls = ArchivedAnswer(folder)
        else:
            state = restore(parent, dest, data["parent"])
            calls = None
            assert event["source"] == owner
        before = deepcopy(state["databases"])
        with (
            closing(RentalWorld(dest, state)) as world,
            closing(
                Commons(
                    world.store,
                    root=ROOT,
                    viewer=owner,
                    sessions=list(state["directory"]),
                )
            ) as view,
            world.store.open(REVIEWER, root=ROOT) as reviewer,
        ):
            review_forge(world, owner, REVIEWER, view).register(reviewer, calls=calls)
            heads = world.store.provider.heads()
            result = reviewer.terminal(command(folder, event))
            assert heads == world.store.provider.heads()
            assert before == state["databases"]
            assert all(row[0] == "test" for row in world.access)
        verify(parent, data["parent"])
        print(
            data["model"],
            case,
            data["arm"],
            event["source"],
            result.exit_code,
            result.stdout.strip()[-140:],
            result.stderr.strip()[-150:],
        )
        if delegate:
            assert result and "passed" in result.stdout
            return "suite passed"
        if "AssertionError" in result.stderr:
            assert case != "healthy" and result.stdout
            return "assertion reproduced"
        assert result, result
        return "probe completed"


def main(root):
    outcomes = Counter()
    for path in sorted(root.glob("*/*/*/overnight.json")):
        data = load(path)
        for event in data["executions"]:
            delegate = event["source"].startswith(REVIEWER + ".")
            if delegate or "cannot import name 'call' from 'host'" in event.get(
                "stderr", ""
            ):
                outcomes[replay(path.parent, data, event, delegate)] += 1
    print(outcomes)
    assert outcomes["suite passed"] == 6 and sum(outcomes.values()) == 14


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
