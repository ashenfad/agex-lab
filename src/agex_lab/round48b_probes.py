"""Reproduce specific service and pytest use cases offline on saved businesses."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from .pilot import load
from .round45_review import branch
from .round48 import HOME


def original_tests(base):
    for arm in ("notes/wake", "board/manual"):
        folder = base / "sol" / arm / "dashboard"
        (write,) = [
            p["args"]
            for m in load(folder / "trace.json")["messages"]
            for p in m["parts"]
            if p["kind"] == "tool_call"
            and p["name"] == "file_write"
            and p["args"]["path"].endswith("/tests/test_staging.py")
            and "pytest.mark.parametrize" in p["args"]["content"]
        ]
        with branch(folder) as world, world.session(HOME) as (ws, *_):
            ws.files.write(write["path"], write["content"])
            result = ws.terminal("ws-pytest -v tests/test_staging.py")
            print(arm, result.stdout, result.stderr)
            if not result:
                raise ValueError(arm)


def board_read(folder):
    with branch(folder) as world:
        world.register("brief-reader", "One-off reader")
        saved = deepcopy(world.state["databases"])
        with world.session("brief-reader") as (ws, *_):

            def call(command):
                result = ws.terminal("ws-service call board " + command)
                if not result:
                    raise ValueError(result.stderr)
                return json.loads(result.stdout)

            head = ws.head
            live = call("GET /api/posts")
            assert live
            assert call("GET /api/posts --env test") == []
            post = call(
                """POST /api/posts --env test --json '{"author":"brief-reader","text":"testing"}'"""
            )
            assert call("GET /api/posts --env test") == [post]
            assert call("GET /api/posts") == live
            invalid = ws.terminal(
                "ws-service call board POST /api/posts --env test --json '{}'"
            )
            assert not invalid and "400" in invalid.stderr and not invalid.stdout
            assert not ws.files.exists("ws-services.toml") and ws.head == head
            assert world.state["databases"] == saved
            print(folder, len(live), "live posts, test write isolated, no binding")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    args = parser.parse_args()
    original_tests(args.previous)
    for model in ("deepseek", "sol"):
        board_read(args.previous / model / "board" / "stock")
