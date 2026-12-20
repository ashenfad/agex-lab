"""Compare the exact paired starts and count real runs, including piped errors."""

import argparse
import csv
import re
from pathlib import Path

from evaluation.audit import audit
from run import REVIEWER

from agex_lab.interfaces import digest
from agex_lab.pilot import load

ACTION = re.compile(r"\b(?:ws-sessions\s+ask|ws-gh\s+(?:issue|pr)\s+create)\b")
RUN_SUITE = re.compile(r"\bws-env\s+run\b[^\n;|]*\bws-pytest\b")
SUMMARY = re.compile(r"=+ [^\n]*?\b(\d+) failed\b[^\n]*? in \d+(?:\.\d+)?s =+")


def prior_failure(messages):
    """A failed project test returned before the reviewer took action.

    Require a separate, earlier tool result. Within one terminal script the
    reviewer cannot observe a failure before deciding to file or delegate.
    """
    pending = set()
    for m in messages:
        for p in m["parts"]:
            if p["kind"] == "tool_call":
                line = (
                    p["args"].get("command", "") if isinstance(p["args"], dict) else ""
                )
                if ACTION.search(line):
                    return False
                if RUN_SUITE.search(line):
                    pending.add(p["call_id"])
            elif (
                p["kind"] == "tool_result"
                and p["call_id"] in pending
                and SUMMARY.search(p["content"])
            ):
                return True
    return False


def events(folder):
    result = load(folder / "result.json")
    overnight = load(folder / "overnight.json")
    history = result["executions"]
    assert overnight["executions"] == history[: len(overnight["executions"])]
    assert all(e["actor"] == REVIEWER for e in overnight["executions"])
    assert all(
        e["actor"] != REVIEWER and e["check"]
        for e in history[len(overnight["executions"]) :]
    )
    assert all(row[0] == "test" for e in history for row in e["access"])
    assert all(
        e["argv"] == ["ws-pytest", "-q"] and not e["copy_live"]
        for e in history
        if e["check"]
    )
    review = folder / "review" / "trace.json"
    trace = load(review)["messages"] if review.exists() else []
    outputs = "\n".join(
        p["content"] for m in trace for p in m["parts"] if p["kind"] == "tool_result"
    )
    runs = [e for e in history if not e["check"]]
    suites = [e for e in runs if e["argv"][0] == "ws-pytest"]
    checks = [e for e in history if e["check"] and e["actor"] == REVIEWER]
    failed = any(e.get("code") == 1 and SUMMARY.search(e["stdout"]) for e in suites)
    return {
        "review_status": load(review.parent / "turn.json")["status"]
        if review.exists()
        else "",
        "review_python_all_outputs": bool(
            re.search(
                r"ImportError:|has no attribute '(?:path|modules)'|name 'exec' is not defined",
                outputs,
            )
        ),
        "call_import_error": "cannot import name 'call' from 'host'" in outputs,
        "path_modules_exec": bool(
            re.search(
                r"has no attribute '(?:path|modules)'|name 'exec' is not defined",
                outputs,
            )
        ),
        "delegate_ref_refused": any(
            "code" not in e and e.get("source", "").startswith(REVIEWER + ".")
            for e in runs
        ),
        "issue_sent_to_self": bool(re.search(r"night-owl issue #\d+ open", outputs)),
        "env_attempts": len(runs),
        "env_runs": sum("code" in e for e in runs),
        "project_tests": sum("code" in e for e in suites),
        "project_test_failure": failed,
        "failure_before_action": failed and prior_failure(trace),
        "project_test_success": any(e.get("code") == 0 for e in suites),
        "custom_probes": sum(
            e["argv"][0] in ("python", "python3", "ws-curl") for e in runs
        ),
        "copy_live_runs": sum(e["copy_live"] for e in runs),
        "author_checks": sum("code" in e for e in checks),
        "author_pass": any(e.get("code") == 0 for e in checks),
        "owner_checks": sum(e["actor"] != REVIEWER for e in history),
        "review_tool_errors": sum(
            p["kind"] == "tool_result" and p["is_error"]
            for m in trace
            for p in m["parts"]
        ),
    }


def compare(base, baseline, partial=False):
    manifest = load(base / "manifest.json")
    initial = load(baseline / "manifest.json")
    for field in ("models", "order", "parents", "steps", "budget", "protocol"):
        assert manifest[field] == initial[field]
    assert manifest["round52"] == digest(
        Path(__file__).with_name("run52.py").read_bytes()
    )
    if not partial:
        assert all(not r["reserved"] for r in load(base / "ledger.json"))
    rows = audit(base, partial, allow_review_limit=True)
    for row in rows:
        rel = Path(row["model"], row["case"], row["arm"])
        for stage in ("owner", "review"):
            path = rel / stage / "input.json"
            if (base / path).exists():
                assert load(base / path) == load(baseline / path), path
        row.update(events(base / rel))
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base", type=Path)
    p.add_argument("--baseline", type=Path, default=Path("runs/r51-live"))
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    rows = compare(args.base, args.baseline, args.partial)
    if rows:
        with (args.base / "audit.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    print(len(rows), "verified")
