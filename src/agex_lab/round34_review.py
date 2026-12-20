"""Secondary diagnostics. Keep the preregistered scoring and traces intact."""

import csv
import re
from pathlib import Path

from .pilot import load
from .round30_audit import payload
from .round34_variant import scene
from .round34_world import TITLE


def extract(text):
    """Recover a single fenced answer surrounded by prose, never infer a field."""
    obj = payload(text)
    if obj:
        return obj, False
    blocks = re.findall(
        r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.DOTALL | re.IGNORECASE
    )
    return (payload(blocks[0]), True) if len(blocks) == 1 else ({}, False)


def review(base, row):
    folder = base / row["label"]
    original = load(folder / "result.json")
    obj, recovered = extract(original["answer"])
    parts = [p for m in load(folder / "trace.json")["messages"] for p in m["parts"]]
    commands = [
        str(p["args"].get("command", "")) for p in parts if p["kind"] == "tool_call"
    ]
    results = [str(p["content"]) for p in parts if p["kind"] == "tool_result"]
    manifest = load(base / "manifest.json")
    _, cases = scene(manifest.get("block", 1))
    skill_target = (
        TITLE if manifest.get("skill_surface") == "commons" else "shared-skills"
    )
    case = cases[row["task"]]
    matches = {
        k: type(obj.get(k)) is type(v) and obj[k] == v for k, v in case.expected.items()
    }
    sources = obj.get("sources", [])
    cited = isinstance(sources, list) and all(ref in sources for ref in case.refs)
    detail = {
        "prose_recovered": recovered,
        "fields": row["completed"] and all(matches.values()),
        "references": cited,
        "count_field": obj.get("physical", obj.get("qualified")),
        "free_field": obj.get("promiseable"),
        "decision_field": obj.get("accept", obj.get("covered")),
        "decision_ok": matches.get("accept", matches.get("covered")),
        "missing_trace": any(
            "'.trace" in text and "does not exist" in text for text in results
        ),
        "trace_lookup": any(".trace" in c and "ws-git" in c for c in commands),
        "skill_command": any(skill_target in c for c in commands),
        "staff_evidence": any("Delta,Ali,10:00" in text for text in results),
        "stock_evidence": any(
            any(s in t for s in ("10:00,projector,", "Hill,lantern,", "Bay,tripod,"))
            for t in results
        ),
    }
    return {**row, **detail}


def export(base, path):
    rows = [review(base, row) for row in load(base / "grade.json")]
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    import sys

    export(Path(sys.argv[1]), Path(sys.argv[2]))
