"""Offline paired checks on the frozen Round 4 artifacts."""

import json
from collections import Counter

from .commons import ARMS, STAGES, grade, jobs, label, produce, protocol
from .commons_tip import eligible, inputs
from .commons_view import prepare, snapshot
from .interfaces import digest
from .pilot import load, restore_files
from .report import selection_matches, terminal_signals
from .scenarios import catalog


def records(base):
    manifest = load(base / "manifest.json")
    if (
        manifest["study"] != "commons"
        or protocol(manifest["protocol"]) != manifest["protocol"]
    ):
        raise ValueError("Changed producer protocol")
    if (base / "consumer.json").exists():
        consumer = load(base / "consumer.json")
        if protocol(consumer) != consumer:
            raise ValueError("Changed consumer protocol")
    if (base / "producers.json").exists() and snapshot(base) != load(
        base / "producers.json"
    ):
        raise ValueError("Changed producer files")
    if (base / "reviewed.json").exists():
        meta = load(base / "review.json")
        if (
            protocol(meta["protocol"]) != meta["protocol"]
            or any(
                digest((base / k / "trace.json").read_bytes()) != v
                for k, v in meta["traces"].items()
            )
            or snapshot(base / "review") != load(base / "reviewed.json")
        ):
            raise ValueError("Changed review inputs or outputs")
    tip_jobs = []
    if (base / "tip.json").exists():
        meta = load(base / "tip.json")
        tip_jobs = list(eligible(base))
        if meta["protocol"] != protocol(["commons_tip"]) or meta["jobs"] != [
            list(j) for j in tip_jobs
        ]:
            raise ValueError("Changed tip comparison")
    for stage in (*STAGES, "review", "tip"):
        kind = "produce" if stage == "review" else stage
        for job in tip_jobs if stage == "tip" else jobs(kind):
            model, case, arm, source = job
            key = label(kind, job)
            if stage == "review":
                key = "review/" + key
            folder = base / key
            if not (folder / "grade.json").exists():
                continue
            output, trace = restore_files(folder)
            result = load(folder / "result.json")
            request = load(folder / "request.json")
            if stage == "review":
                from .commons_review import REVIEW

                parent = load(base / label(kind, job) / "trace.json")
                if request["parent"] != parent["run_id"] or request["prompt"] != REVIEW:
                    raise ValueError(f"Unmatched review {key}")
                kwargs, expected = produce(case)
                if (
                    request["primer"] != kwargs["primer"] + "\n"
                    or request["settings"] != kwargs["config"]
                ):
                    raise ValueError(f"Changed review settings {key}")
            elif stage == "tip":
                _, expected, matched = inputs(base, job)
                if matched != request:
                    raise ValueError(f"Changed handoff tip {key}")
            else:
                if stage == "produce":
                    kw, expected = produce(case)
                elif stage == "find":
                    # The prompt and the input document are size-independent.
                    # Only the ID mapping requires the full seeded catalog.
                    kw, _ = prepare(base, stage, (model, case, arm, "8"))
                    _, expected = catalog(case, int(source))
                else:
                    kw, expected = prepare(base, stage, job)
                directory = kw.get("directory")
                primer = kw["primer"] + ("\n" + directory.primer if directory else "")
                if (
                    request["prompt"] != kw["prompt"]
                    or request["primer"] != primer
                    or request["settings"] != kw["config"]
                    or request["inputs"]
                    != {p: digest(b) for p, b in kw["tree"].items()}
                ):
                    raise ValueError(f"Unmatched request {key}")
            score = grade(
                "reuse" if stage == "tip" else kind, case, expected, trace, output
            )
            if score != load(folder / "grade.json") or request["expected"] != expected:
                raise ValueError(f"Unmatched grade {key}")
            events = (
                load(folder / "events.json")
                if (folder / "events.json").exists()
                else []
            )
            reads = {e["args"][0] for e in events if e["command"] == "read"}
            commands = [
                p["args"].get("command", "")
                for m in trace["messages"]
                for p in m["parts"]
                if p["kind"] == "tool_call" and p.get("name") == "terminal"
            ]
            tool_calls = [
                p["args"]
                for m in trace["messages"]
                for p in m["parts"]
                if p["kind"] == "tool_call"
            ]
            yield {
                "sys_path": any("sys.path" in str(a) for a in tool_calls),
                "loop_refusal": any(
                    "control flow is not supported" in p["content"]
                    for m in trace["messages"]
                    for p in m["parts"]
                    if p["kind"] == "tool_result"
                ),
                "tip_eligible": job in tip_jobs,
                "label": key,
                "stage": stage,
                "model": model,
                "case": case,
                "arm": arm,
                "source": source,
                **score,
                "status": result["status"],
                "actions": len(result["tools"]),
                "requests": result["requests"],
                "usd": result["usd"],
                **result["usage"],
                **terminal_signals(trace),
                "lenient": selection_matches(trace, expected)
                if stage == "find"
                else None,
                "directory": any(e["command"] == "ws-sessions" for e in events),
                "ranked": any("query" in e for e in events),
                "mount_mentioned": any("/commons" in s for s in commands),
                "files_read": len(reads),
                "about": sum(p.endswith("/ABOUT.md") for p in reads),
                "source_ids": sum(p.endswith("/.source.json") for p in reads),
                "code": sorted(p for p in reads if p.endswith(".py")),
                "git": any(e["command"] == "ws-git" for e in events),
            }


def summary(rows):
    def total(k):
        return sum(r[k] for r in rows)

    def used(k):
        return sum(bool(r[k]) for r in rows)

    return (
        f"{total('passed'):>2}/{len(rows):<3} {total('actions'):>4} {total('requests'):>4} "
        f"{total('input_tokens'):>8} {used('directory'):>3} {used('files_read'):>3} "
        f"{used('grep_attempt'):>3} {used('truncated'):>3} {total('usd'):>8.5f}"
    )


def report(base):
    rows = list(records(base))
    ledger = load(base / "ledger.json") if (base / "ledger.json").exists() else []
    counts = Counter(c["label"] for c in ledger if not c["reserved"])
    if any(counts[r["label"]] != r["requests"] for r in rows):
        raise ValueError("Request count mismatch")
    (base / "results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    print("Condition              Pass   Acts Reqs   Inputs Dir  FS Grep Cut      USD")
    for stage in ("produce", "review", "find", "reuse", "tip"):
        group = [r for r in rows if r["stage"] == stage]
        print(f"{stage:<22} {summary(group)}")
        if stage == "find":
            for arm in ARMS:
                subset = [r for r in group if r["arm"] == arm]
                for s in ("8", "40", "200"):
                    print(
                        f"  {arm + ' ' + s:<20} {summary([r for r in subset if r['source'] == s])}"
                    )
                print(f"  {arm:<20} {summary(subset)}")
        elif stage == "tip":
            matched = [r for r in rows if r["stage"] == "reuse" and r["tip_eligible"]]
            print(f"  {'Matched no tip':<20} {summary(matched)}")
        elif stage == "reuse":
            for arm in ("isolated", "commons"):
                print(f"  {arm:<20} {summary([r for r in group if r['arm'] == arm])}")
        else:
            print(
                "  Listings",
                sum(len(r["listings"]) for r in group),
                "private marker hits",
                sum(r["leak"] for r in group),
            )
    if (
        rows
        and not any(c["reserved"] for c in ledger)
        and set(counts) == {r["label"] for r in rows}
    ) and abs(sum(c["usd"] for c in ledger) - sum(r["usd"] for r in rows)) > 1e-8:
        raise ValueError("Ledger and trial cost mismatch")
    settled = sum(c["usd"] for c in ledger if not c["reserved"])
    print(
        f"{len(rows)} grades rechecked. {len(ledger)} requests. "
        f"Estimated USD {settled:.5f}. {sum(c['reserved'] for c in ledger)} pending holds."
    )
