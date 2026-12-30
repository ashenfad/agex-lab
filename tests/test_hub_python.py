"""The Python round, rehearsed by scripted agents. No model runs here."""

import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from agex_lab.hub import COMMAND_PIN, PIN, problem
from agex_lab.hub_python import (
    ARMS,
    TURNS,
    bare_end,
    charted,
    language,
    month_of,
    numbers,
    packages,
    planned_right,
    quarter_right,
    rider_of,
    series,
    table,
    tells,
    trial,
)
from agex_lab.worlds.tables import (
    KEPT_RIDES,
    MONTHLY,
    ORDERS,
    PLANNED,
    QUARTER,
    RAW_RIDES,
    SHORT,
    SHORTFALL,
    WEEKEND,
    WEEKEND_RIDES,
)

missing = problem(python=True) or problem(COMMAND_PIN, python=True)
needs_python = pytest.mark.skipif(
    bool(missing) or not os.getenv("AGEX_LAB_BROWSER"),
    reason=str(missing or "Requires Chromium"),
)


def test_prompts_name_no_tool():
    for prompt in (prompt for turns in TURNS.values() for prompt in turns):
        words = ("python", "pandas", "run_", "cache", "skill", "script", "terminal")
        assert not any(word in prompt.lower() for word in words)


def test_mistakes_change_the_answers(tmp_path):
    # Repeats written another way, which comparing whole rows misses.
    (tmp_path / "orders.csv").write_text(ORDERS["uploads/orders.csv"])
    orders = pd.read_csv(tmp_path / "orders.csv")
    assert len(orders.drop_duplicates()) > orders.order.nunique() == 1200
    # Rides that should be left out, which move both later answers.
    weekend = Counter(
        row[3] for row in RAW_RIDES if row[5] == "member" and row[1].weekday() > 4
    )
    assert weekend[WEEKEND] != WEEKEND_RIDES
    raw = Counter((row[5], row[1].month) for row in RAW_RIDES)
    assert not set(raw.values()) & set(MONTHLY.values())
    assert len(set(MONTHLY.values())) == 24
    everyone = Counter(row[2] for row in KEPT_RIDES if row[0].weekday() > 4)
    assert everyone[WEEKEND] != WEEKEND_RIDES
    # No answer depends on the computer's time zone.
    for zone in ("America/Los_Angeles", "Europe/London"):
        tz = ZoneInfo(zone)
        for row in RAW_RIDES:
            start, end = (t.replace(tzinfo=tz).timestamp() for t in row[1:3])
            assert end - start == (row[2] - row[1]).total_seconds()
    # One region and month is clearly the worst.
    gaps = sorted((target - total for *_, total, target, _ in QUARTER), reverse=True)
    assert gaps[0] == SHORTFALL > gaps[1] + 500
    assert SHORT[1] == "2026-02"


def test_reads_answers_as_people_write_them():
    assert numbers("£1,917.75 in 2026, or 57,369 of 60000.") == [
        1917.75,
        2026,
        57369,
        60000,
    ]
    assert tells("a median of **12.2** minutes", 12.2333, 0.06)
    assert not tells("a median of 12.5 minutes", 12.2333, 0.06)


def saved(columns, rows):
    lines = [",".join(map(str, row)) for row in (columns, *rows)]
    return {"t.csv": "\n".join(lines).encode()}


def test_reads_the_saved_tables():
    head = ("Region", "Month", "Revenue", "Target", "Met")
    rows = [(*row[:4], "Yes" if row[4] else "No") for row in QUARTER]
    assert quarter_right(table(saved(head, rows), "t.csv"))
    assert not quarter_right(table(saved(head, rows[1:]), "t.csv"))
    assert not quarter_right(table(saved(head, [*rows, rows[0]]), "t.csv"))
    off = [(*rows[0][:2], rows[0][2] + 4.5, *rows[0][3:]), *rows[1:]]
    assert not quarter_right(table(saved(head, off), "t.csv"))
    assert not quarter_right(table({}, "t.csv"))

    best = sorted(PLANNED.items(), key=lambda row: -row[1])
    assert planned_right(table(saved(("home", "kwh"), best), "t.csv"))
    assert not planned_right(table(saved(("home", "kwh"), best[::-1]), "t.csv"))
    assert not planned_right(table(saved(("home", "kwh"), best[1:]), "t.csv"))
    assert not planned_right(table({}, "t.csv"))


def test_reads_charts():
    assert series({"dtype": "i1", "bdata": "AQI="}) == [1, 2]
    for label in (3, "3", "03", "2025-03", "2025-03-01T00:00", "Mar", "March 2025"):
        assert month_of(label) == 3
    assert month_of("member") is month_of("casual") is None
    assert rider_of("Members") == "member" and rider_of("Members and casual") is None

    months, riders = range(1, 13), ("member", "casual")
    names = [f"2025-{m:02}" for m in months]
    by_rider = [
        {"name": r, "x": names, "y": [MONTHLY[r, m] for m in months]} for r in riders
    ]
    by_month = [
        {
            "name": n,
            "orientation": "h",
            "x": [MONTHLY[r, m] for r in riders],
            "y": riders,
        }
        for m, n in zip(months, names, strict=True)
    ]
    backwards = [{**trace, "y": trace["y"][::-1]} for trace in by_rider]
    swapped = [{**t, "name": r} for t, r in zip(by_rider, riders[::-1], strict=True)]
    unnamed = [{"y": trace["y"]} for trace in by_rider]

    def shown(data, path="/workspace/ui/a.plotly.json"):
        part = {"kind": "text", "text": f"Here: ![Rides]({path})"}
        run = {"messages": [{"role": "assistant", "parts": [part]}]}
        tree = {
            "ui/a.plotly.json": json.dumps({"data": data}).encode(),
            "ui/a.png": b"",
        }
        return charted(SimpleNamespace(runs=[run], tree=tree), 0)

    assert shown(by_rider) == shown(by_month) == ("plotly", True)
    for wrong in (by_rider[:1], backwards, swapped):
        assert shown(wrong) == ("plotly", False)
    assert shown(unnamed) == ("plotly", None)
    assert shown([], "ui/a.png") == ("png", None)
    assert shown(by_rider, "ui/missing.png") == ("none", False)


def test_reads_how_code_was_run():
    for command in ("python a.py", "cat x | python3 -", "cd a && python -c 'x'"):
        assert language("terminal", {"command": command}) == "python"
    assert language("terminal", {"command": "cat skills/python-data/SKILL.md"}) is None
    assert language("terminal", {"command": "run-ts a.ts"}) == "ts"
    assert language("run_python", {"code": "1"}) == "python"

    def typed(code):
        return bare_end(f"python - <<'EOF'\n{code}\nEOF")

    asked = "await import('xlsx'); import { x } from 'https://esm.sh/fflate@0.8.2'"
    assert packages(asked) == ["xlsx", "fflate@0.8.2"]
    assert not packages("import { db } from 'host'; import a from './a.js'")
    assert typed("x = 1\nx") and typed("df.head()")
    assert not typed("print(1)") and not typed("df.to_csv('a.csv')")
    assert not typed("x = 1") and not typed("x = (")
    assert not bare_end("ls")


@needs_python
def test_grader_tells_outcomes_apart(tmp_path):
    names = [(task, arm) for task, arms in ARMS.items() for arm in arms]
    with ThreadPoolExecutor(3) as pool:
        runs = pool.map(lambda n: trial(tmp_path / "-".join(n), *n), names)
        rows = dict(zip(names, runs, strict=True))
    for (task, arm), row in rows.items():
        assert row["status"] == "completed" and not row["timed_out"]
        assert bool(row["python"]) == (arm != "none")
        assert bool(row["run_python"]) == (arm == "tool")
        assert row["works"] == (arm == "tool" or (task, arm) == ("follow", "command"))
        studio = json.loads((tmp_path / f"{task}-{arm}/input.json").read_text())
        assert studio["studio"] == (COMMAND_PIN if arm == "command" else PIN)

    # Counted the orders that the export wrote twice.
    clean = rows["clean", "command"]
    assert clean["told"] and not clean["table"] and clean["skill"]
    assert clean["bad_quoting"] == clean["bare_end"] == clean["silent"] == 1

    # Forgot what the first message left out.
    forgot = rows["follow", "none"]
    assert forgot["left"] and forgot["median"] and not forgot["station"]
    assert forgot["chart_kind"] == "plotly" and forgot["chart"] and forgot["ts"] == 3

    again, kept = rows["follow", "command"], rows["follow", "tool"]
    assert again["reread"] == 2 and not again["cached"] and again["bare_end"] == 1
    assert again["chart_kind"] == "png" and kept["chart_kind"] == "plotly"
    assert kept["cached"] == 1 and kept["cache_read"] == 2 and not kept["reread"]

    # A guess, then insulation's levels taken as 0, 1 and 2.
    assert not rows["model", "none"]["error"]
    ordinal = rows["model", "command"]
    assert not ordinal["error"] and not ordinal["table"] and ordinal["told"]
    fitted = rows["model", "tool"]
    assert fitted["refused"] == "sklearn.linear_model" and fitted["cache_refused"] == 1
