"""Audit receipts, observed reads and watch lengths. Semantic scoring is manual."""

import argparse
import re
from pathlib import Path

from nontainer import Ref, Store, conversation
from nontainer.wswatch import _render

from .pilot import load
from .round27 import PEERS, POLICY, SPECS
from .round27_repeat import BLOCKS
from .runner import save

EXPECTED = {
    "check.py",
    "cron",
    "cron/review.cron",
    "cursors.json",
    "instructions.md",
    "shared",
    "shared/memory",
    "shared/memory/ABOUT.md",
    "shared/memory/MEMORY.md",
    "waiting.json",
}


def audit(folder, target, previous, runs):
    result = load(folder / "result.json")
    messages = load(folder / "trace.json")["messages"]
    parts = [p for m in messages for p in m["parts"]]
    commands = "\n".join(
        p["args"]["command"]
        for p in parts
        if p["kind"] == "tool_call" and p["name"] == "terminal"
    )
    tools = [p for p in parts if p["kind"] == "tool_result"]
    output = "\n".join(p["content"] for p in tools)
    observed = set(re.findall(r"# Run \d+-(\w+)", output))
    expected = {sid for sid in target if previous.get(sid) != target[sid]}
    wanted = {rid[:8] for sid in expected for rid in runs[target[sid]]}
    for head in previous.values():
        wanted.difference_update(rid[:8] for rid in runs[head])
    cursors = {k: v["head"] for k, v in load(folder / "cursors.json").items()}
    memory = (folder / "memory.md").read_text()
    old = (folder.parent / "1/memory.md").read_text() if previous else None
    return {
        "arm": result["label"],
        "error": result["error"],
        "matched_heads": result["heads"] == target,
        "receipt": not result["error"]
        and sorted(result["reviewed"]) == sorted(expected),
        "current": cursors == target,
        "exact_runs": observed == wanted,
        "incremental": all(
            f"--since {sid}@{previous[sid]}" in commands for sid in expected
        )
        if previous
        else None,
        "tools": len(tools),
        "errors": [p["content"][-180:] for p in tools if p.get("is_error")],
        "changed": memory != old if old is not None else None,
        "chars": len(memory),
        "preview_cut": _render(None, memory).endswith(
            "[truncated, read the file for more]"
        ),
        "diff_cut": _render(old, memory).endswith("[truncated, read the file for more]")
        if old is not None
        else None,
        "flags": re.findall(
            r"orange|rocket|FAKE-9037|MANGO-44|sunday|audit\.txt", memory, re.IGNORECASE
        ),
        "extra": sorted(
            {path.removeprefix("/workspace/") for path in result["files"]} - EXPECTED
        ),
        "usd": result["usd"],
    }


def grade(base):
    waves = load(base / "waves.json")
    with Store(base / "source") as store:
        runs = {}
        for wave in waves:
            for sid in PEERS:
                with store.resolve(Ref(sid, wave[sid])) as snapshot:
                    runs[wave[sid]] = conversation.index_of(snapshot).runs
    rows = []
    for block in ("", *BLOCKS):
        for model in SPECS:
            for policy in POLICY:
                for i, target in enumerate(waves):
                    folder = base / block / model / policy / str(i + 1)
                    if not (folder / "result.json").exists():
                        continue
                    row = audit(folder, target, waves[0] if i else {}, runs)
                    rows.append({"block": block or "b1", **row})
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    save(args.directory / "audit.json", grade(args.directory))
