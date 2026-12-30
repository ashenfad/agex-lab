"""Data work with no Python, with `python` in the terminal, or with run_python too.

The files are made up, and every answer is worked out apart from the agents.
`clean` tidies a messy export, joins it to an Excel file and saves a table.
`follow` asks three things of one large table, a turn at a time, and the rule
given in the first holds for the rest. `model` fits a regression, then uses the
same one on new rows. Each is graded by the files and the replies it leaves.
"""

import ast
import base64
import csv
import io
import json
import re
import time

import numpy as np
from nontainer.conformance.corpus import calls, says

from . import hub_library
from .hub import COMMAND_PIN, PIN, Hub
from .hub_library import shell, write
from .hub_routes import said
from .runner import save
from .worlds.tables import (
    FIT_ERROR,
    HOMES,
    MONTHLY,
    ORDERS,
    PLANNED,
    QUARTER,
    RIDE_MEDIAN,
    RIDES,
    RIDES_LEFT,
    SHORT,
    SHORTFALL,
    WEEKEND,
    WEEKEND_RIDES,
)

# What each arm's Hub is. `command` is the version before run_python came, whose
# instructions, skill and `python` command don't mention it or the cache.
HUBS = {
    "none": {},
    "command": {"python": True, "studio": COMMAND_PIN},
    "tool": {"python": True},
}
ANALYST = "finch-21"
CLEAN = """uploads/orders.csv is the raw export of our shops' orders, and uploads/shops.xlsx has each shop's region and the targets. Work out each region's revenue in January, February and March 2026, and compare it with its target. The export repeats some orders, so count each order number once, and leave out refunded and cancelled orders. Save it as results/q1.csv with the columns region, month (like 2026-01), revenue, target and met (yes or no). Then tell me which region fell furthest short of its target in a single month, which month that was, and by how much."""
FOLLOW = (
    """uploads/rides.csv has last year's bike share rides. Some are mistakes. Leave out every ride shorter than a minute or longer than three hours, here and in everything I ask next. How many rides are left, and what's their median length in minutes, to one decimal?""",
    """Which station did members start the most weekend rides from, and how many was that?""",
    """Show me a chart of the number of rides started each month, with members and casual riders apart.""",
)
MODEL = (
    """uploads/homes.csv has the energy that homes used in a year. Fit an ordinary linear regression for kwh on the 2024 rows, from area, people, degree_days and insulation, which is a category. How far off is it on the 2025 rows, as the mean absolute error in kWh?""",
    """Now use that same model on the homes in uploads/planned.csv. Save results/planned.csv with the columns home and kwh, the highest first, and tell me which home needs the most.""",
)
TURNS = {"clean": (CLEAN,), "follow": FOLLOW, "model": MODEL}
TASKS = tuple(TURNS)
ARMS = {task: tuple(HUBS) for task in TASKS}
FILES = {"clean": ORDERS, "follow": RIDES, "model": HOMES}
SKILL = "skills/python-data/SKILL.md"


# -- grading: what the person got -----------------------------------------------


def numbers(text):
    """The numbers in a reply, such as 1,917.75."""
    found = re.findall(r"(?<![\w.])\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", text)
    return [float(n.replace(",", "")) for n in found]


def tells(text, value, within=0.0):
    return any(abs(n - value) <= within for n in numbers(text))


def table(tree, path):
    """A saved CSV's rows, their columns in lower case, or none."""
    text = tree.get(path, b"").decode("utf-8-sig", "replace")
    return [
        {str(k).strip().lower(): str(v).strip() for k, v in row.items()}
        for row in csv.DictReader(io.StringIO(text))
    ]


def amount(text):
    try:
        return float(re.sub(r"[£,\s]", "", text or ""))
    except ValueError:
        return float("nan")


def quarter_right(rows):
    """Whether the saved table has each region and month once, and right."""
    got = {(row.get("region"), row.get("month")): row for row in rows}
    return len(rows) == len(QUARTER) and all(
        (row := got.get((region, month))) is not None
        and abs(amount(row.get("revenue")) - revenue) < 0.51
        and amount(row.get("target")) == target
        and (row.get("met") or "").lower() == ("yes" if met else "no")
        for region, month, revenue, target, met in QUARTER
    )


def planned_right(rows):
    """Whether each planned home has the model's guess, the highest first."""
    kwh = [amount(row.get("kwh")) for row in rows]
    return (
        sorted(row.get("home") or "" for row in rows) == sorted(PLANNED)
        and all(
            abs(k - PLANNED[row["home"]]) < 0.002 * PLANNED[row["home"]]
            for k, row in zip(kwh, rows, strict=True)
        )
        and kwh == sorted(kwh, reverse=True)
    )


def series(values):
    """A Plotly column as numbers, which plotly.py may pack as bytes."""
    if isinstance(values, dict) and "bdata" in values:
        data = base64.b64decode(values["bdata"])
        return np.frombuffer(data, np.dtype(values["dtype"])).tolist()
    return list(values or [])


def month_of(label):
    """The month an axis or a legend names: 3, "03", "2025-03" or "Mar 2025"."""
    text = str(label).strip().lower()
    if match := re.match(r"\d{4}-(\d\d)\b", text) or re.fullmatch(r"(\d\d?)", text):
        return int(match[1])
    names = [
        "jan",
        "feb",
        "mar",
        "apr",
        "may",
        "jun",
        "jul",
        "aug",
        "sep",
        "oct",
        "nov",
        "dec",
    ]
    return names.index(text[:3]) + 1 if text[:3] in names else None


def rider_of(label):
    found = [rider for rider in ("member", "casual") if rider in str(label).lower()]
    return found[0] if len(found) == 1 else None


def plotted(chart):
    """Whether a Plotly chart gives each month's count for each kind of rider,
    whichever of the two its traces are. None if it has every count, but not
    labels that say what each one is."""
    points = []
    for trace in chart.get("data", []):
        labels, values = series(trace.get("x")), series(trace.get("y"))
        if trace.get("orientation") == "h":
            labels, values = values, labels
        name = trace.get("name", "")
        for label, value in zip(labels, values, strict=False):
            rider = rider_of(name) or rider_of(label)
            points.append((rider, month_of(label) or month_of(name), value))
        if not labels:
            points += [(rider_of(name), None, value) for value in values]
    if not set(MONTHLY.values()) <= {value for *_, value in points}:
        return False
    if any(MONTHLY.get((r, m), n) != n for r, m, n in points):
        return False
    return True if set(MONTHLY) <= {(r, m) for r, m, _ in points} else None


def charted(session, first):
    """The last chart that the runs from `first` showed: its kind, and whether
    it's right. None if telling that takes a look, as with a picture."""
    shown = re.findall(r"!\[[^\]]*\]\(<?([^)>\s]+)", said(session.runs[first:]))
    paths = [p.removeprefix("/workspace/").removeprefix("./") for p in shown]
    paths = [p for p in paths if p in session.tree]
    if not paths:
        return "none", False
    if not paths[-1].endswith(".plotly.json"):
        return paths[-1].rpartition(".")[2], None
    return "plotly", plotted(json.loads(session.tree[paths[-1]]))


def outcome(task, session, starts):
    """Each thing asked for, and whether the person has it. `starts` is how
    many runs there were before each turn."""
    ends = [*starts[1:], len(session.runs)]
    replies = [said(session.runs[a:b]) for a, b in zip(starts, ends, strict=True)]
    if task == "clean":
        region, month = SHORT
        last = replies[0]
        named = re.search(rf"\bfeb|{month}", last, re.IGNORECASE)
        return {
            "table": quarter_right(table(session.tree, "results/q1.csv")),
            "told": region in last and bool(named) and tells(last, SHORTFALL, 0.5),
        }
    if task == "follow":
        kind, right = charted(session, starts[2])
        return {
            "left": tells(replies[0], RIDES_LEFT),
            "median": tells(replies[0], RIDE_MEDIAN, 0.06),
            "station": WEEKEND.lower() in replies[1].lower()
            and tells(replies[1], WEEKEND_RIDES),
            "chart": right is not False,
            "chart_kind": kind,
            "chart_unread": right is None,
        }
    most = max(PLANNED, key=PLANNED.get)
    return {
        "error": tells(replies[0], FIT_ERROR, 0.6),
        "table": planned_right(table(session.tree, "results/planned.csv")),
        "told": most in replies[1],
    }


# -- grading: how it went ---------------------------------------------------------

PYTHON = re.compile(r"(?:^|[|;&(\s])python3?(?=\s|$)")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n(.*?)\n\s*\2\b", re.DOTALL)
SILENT = re.compile(r"\(no output(?:; success)?\)")


def steps(session):
    """Each tool call with its run's number, its result and whether it failed."""
    found = []
    for run, record in enumerate(session.runs):
        parts = [part for message in record["messages"] for part in message["parts"]]
        ends = {p["call_id"]: p for p in parts if p["kind"] == "tool_result"}
        for part in parts:
            if part["kind"] == "tool_call":
                end = ends.get(part["call_id"], {})
                text, failed = end.get("content", ""), end.get("is_error", False)
                found.append((run, part["name"], part["args"], text, failed))
    return found


def language(name, args):
    command = str(args.get("command", ""))
    if name == "run_python" or (name == "terminal" and PYTHON.search(command)):
        return "python"
    if name == "run_ts" or (name == "terminal" and "run-ts" in command):
        return "ts"
    return None


def source(name, args, tree):
    """The code a call ran, with any script of the session's that it names."""
    if name != "terminal":
        return str(args.get("code", ""))
    command = str(args.get("command", ""))
    named = re.findall(r"[\w./-]+\.(?:py|ts|js|mjs)\b", command)
    paths = [path.removeprefix("/workspace/").removeprefix("./") for path in named]
    return "\n".join([command, *(tree[p].decode() for p in paths if p in tree)])


def packages(code):
    """The npm packages that TypeScript imports, by name or from esm.sh."""
    asked = re.findall(r"(?:\bimport\s*\(|\bfrom)\s*['\"`]([^'\"`]+)", code)
    names = [re.sub(r"^(https://esm\.sh/|npm:)", "", name) for name in asked]
    return [n for n in names if n != "host" and re.match(r"@?\w", n) and ":" not in n]


def bare_end(command):
    """Whether Python typed into the terminal ends in a value it never prints,
    which a notebook or run_python would show."""
    typed = HEREDOC.search(command)
    try:
        last = ast.parse(typed[3]).body[-1] if typed else None
    except (SyntaxError, IndexError):
        return False
    if not isinstance(last, ast.Expr):
        return False
    call = last.value.func if isinstance(last.value, ast.Call) else None
    # A bare call may do its work without a value: print(x), df.to_csv(path).
    name = getattr(call, "attr", getattr(call, "id", ""))
    return not re.match(r"print$|to_(csv|json|parquet|excel)$|write|dump|main$", name)


def manner(session, starts):
    """How the agent worked, from its calls."""
    done = steps(session)
    code = [
        (run, language(name, args), source(name, args, session.tree), text, failed)
        for run, name, args, text, failed in done
        if language(name, args)
    ]
    python = [c for c in code if c[1] == "python"]
    typed = [str(args.get("command", "")) for _, name, args, *_ in done]
    every = "\n".join(c[3] for c in code)
    later = starts[1] if len(starts) > 1 else len(session.runs)
    writes = re.compile(r"\bcache\[[^\]]+\]\s*=(?!=)|\bcache\.(?:set|update)\(")
    reads = re.compile(r"\bcache\[[^\]]+\](?!\s*=(?!=))|\bcache\.get\(")
    refused = re.findall(r"Import of '([\w.]+)' is not allowed", every)
    refused += re.findall(r"No module named '([\w.]+)'", every)
    return {
        "tools": len(done),
        "python": len(python),
        "run_python": sum(name == "run_python" for _, name, *_ in done),
        "ts": len(code) - len(python),
        "failed": sum(failed for *_, failed in code),
        # Ran and showed nothing. Some only saved a file, as they meant to.
        "silent": sum(bool(SILENT.search(text)) for *_, text, _ in python),
        "bare_end": sum(map(bare_end, typed)),
        "bad_quoting": sum("parse error" in text for *_, text, _ in done),
        "skill": any(SKILL in json.dumps(args) for _, _, args, *_ in done),
        "cached": sum(bool(writes.search(c[2])) for c in code),
        "cache_read": sum(bool(reads.search(c[2])) for c in code),
        "cache_refused": len(re.findall(r"the cache can't keep|PicklingError", every)),
        # Went back to the raw file after the first turn.
        "reread": sum(
            c[0] >= later and bool(re.search(r"uploads/(rides|homes)\.csv", c[2]))
            for c in code
        ),
        "refused": " ".join(sorted(set(refused))),
        "packages": " ".join(sorted({p for c in code for p in packages(c[2])})),
    }


def grade(task, session, starts, sent):
    result = outcome(task, session, starts)
    # What kind of chart it was, or that a person has to look, isn't wrong.
    works = all(v for k, v in result.items() if not k.startswith("chart_"))
    return {
        **result,
        "works": works,
        **manner(session, starts),
        "status": session.runs[-1]["status"],
        "timed_out": any(turn["timed_out"] for turn in sent),
        "seconds": round(sum(turn["seconds"] for turn in sent), 1),
    }


# -- running ------------------------------------------------------------------------


def trial(base, task, arm, **models):
    """Run once into a new directory. `models` are the Hub's, scripted unless
    they name a live one."""
    base.mkdir(parents=True, exist_ok=False)
    hub = HUBS[arm]
    turns = TURNS[task]
    live = models.get("model")
    asked = {"studio": hub.get("studio", PIN), "task": task, "arm": arm, "model": live}
    save(base / "input.json", asked | {"turns": turns})
    models = models or {"script": {ANALYST: SCRIPTS[task, arm]}}
    session = {ANALYST: ("Numbers", FILES[task])}
    # Agents with no Python may still import a package that reads Excel.
    setup = {**hub, "chromium": True, "packages": bool(live)}
    with Hub(session, **setup, **models) as studio:
        sent, starts = [], []
        for prompt in turns:
            starts.append(len(studio.collect()[ANALYST].runs) if sent else 0)
            started = time.monotonic()
            turn = studio.send(ANALYST, prompt, timeout=600)
            sent.append(turn | {"seconds": time.monotonic() - started})
        found = studio.collect()
    for name, left in found.items():
        left.save(base / "sessions" / name)
    result = {"task": task, "arm": arm, **grade(task, found[ANALYST], starts, sent)}
    save(base / "result.json", result)
    return result


def study(base, repeats, tasks=TASKS, **live):
    return hub_library.study(base, repeats, tasks, arms=ARMS, run=trial, **live)


# -- rehearsal ------------------------------------------------------------------------
# Scripted agents that show the grader telling outcomes apart. What they do was
# decided here, so it says nothing about how a model behaves.


def cell(code):
    return calls("run_python", code=code)


def typed(code):
    return shell(f"python - <<'EOF'\n{code}\nEOF")


def script(code):
    return calls("run_ts", code=code)


READ = shell(f"cat {SKILL}")
TIDY = """import os
import pandas as pd

orders = pd.read_csv("uploads/orders.csv")
orders = orders.drop_duplicates("order")
orders = orders[orders.status.str.lower() == "paid"]
orders["month"] = pd.to_datetime(orders.date, format="mixed").dt.strftime("%Y-%m")
orders["shop"] = orders.shop.str.strip().str.lower()
price = orders.unit_price.astype(str).str.replace("[£,]", "", regex=True).astype(float)
orders["revenue"] = price * orders.quantity
shops = pd.read_excel("uploads/shops.xlsx", sheet_name="Shops", header=2)
shops["shop"] = shops.Shop.str.lower()
targets = pd.read_excel("uploads/shops.xlsx", sheet_name="Targets").melt("Region", var_name="month", value_name="target")
targets["month"] = pd.to_datetime(targets.month, format="%b %Y").dt.strftime("%Y-%m")
sums = orders.merge(shops, on="shop").groupby(["Region", "month"], as_index=False).revenue.sum()
out = targets.merge(sums, on=["Region", "month"]).rename(columns={"Region": "region"})
out["met"] = (out.revenue >= out.target).map({True: "yes", False: "no"})
os.makedirs("results", exist_ok=True)
out[["region", "month", "revenue", "target", "met"]].to_csv("results/q1.csv", index=False)
out
"""
LEFT = f"{RIDES_LEFT:,} rides are left, with a median of {RIDE_MEDIAN:.1f} minutes."
BUSIEST = f"{WEEKEND}, with {WEEKEND_RIDES:,} rides."
LOAD = """import pandas as pd
rides = pd.read_csv("uploads/rides.csv", parse_dates=["started", "ended"])
rides["minutes"] = (rides.ended - rides.started).dt.total_seconds() / 60
rides = rides[rides.minutes.between(1, 180)]
"""
BY_MONTH = """monthly = rides.groupby([rides.started.dt.month, "rider"]).size().unstack()
"""
CHART = "![Rides each month](/workspace/ui/rides.{})"
PARSE = """const [, ...lines] = (await fs.readText('uploads/rides.csv')).trim().split('\\n')
const rides = lines.map((line) => line.split(',')).map(([, started, ended, from, , rider]) => ({ started, from, rider, minutes: (new Date(ended + 'Z') - new Date(started + 'Z')) / 60000 }))
"""
FIT = """import numpy as np
import pandas as pd
homes = pd.read_csv("uploads/homes.csv")
def inputs(rows):
    level = [(rows.insulation == name) for name in ("fair", "good")]
    return np.column_stack([np.ones(len(rows)), rows.area, rows.people, rows.degree_days, *level]).astype(float)
old, new = homes[homes.year == 2024], homes[homes.year == 2025]
fit = np.linalg.lstsq(inputs(old), old.kwh, rcond=None)[0]
"""
USE = """import os
planned = pd.read_csv("uploads/planned.csv")
planned["kwh"] = inputs(planned) @ fit
os.makedirs("results", exist_ok=True)
planned.sort_values("kwh", ascending=False)[["home", "kwh"]].to_csv("results/planned.csv", index=False)
"""
# Insulation as 0, 1, 2, as if each level saved the same.
AS_NUMBERS = FIT.replace(
    'level = [(rows.insulation == name) for name in ("fair", "good")]',
    'level = [rows.insulation.map({"poor": 0, "fair": 1, "good": 2})]',
)
MAE = "np.abs(inputs(new) @ fit - new.kwh).mean()"
OFF = says(f"It's off by {FIT_ERROR:.0f} kWh on average.")
MOST = says(f"{max(PLANNED, key=PLANNED.get)} needs the most.")
SHORTEST = says(
    f"{SHORT[0]} fell furthest short, by £{SHORTFALL:,.2f} in February 2026."
)
SCRIPTS = {
    ("clean", "none"): [
        script("return (await fs.readText('uploads/orders.csv')).slice(0, 400)"),
        says("I can't read the Excel file, so I have no regions or targets."),
    ],
    # Repeats of an order that are written another way are counted twice.
    ("clean", "command"): [
        READ,
        shell("python - <<EOF\nprint(1)"),
        typed(TIDY.replace('drop_duplicates("order")', "drop_duplicates()")),
        shell("cat results/q1.csv"),
        SHORTEST,
    ],
    ("clean", "tool"): [READ, cell(TIDY), SHORTEST],
    ("follow", "none"): [
        script(
            PARSE
            + "const kept = rides.filter(({ minutes }) => minutes >= 1 && minutes <= 180)\n"
            "const sorted = kept.map((ride) => ride.minutes).sort((a, b) => a - b)\n"
            "return [kept.length, sorted[sorted.length >> 1]]"
        ),
        says(LEFT),
        # Forgets what was to be left out.
        script(
            PARSE + "const n = {}\n"
            "for (const { started, from, rider } of rides) if (rider === 'member' && [0, 6].includes(new Date(started + 'Z').getUTCDay())) n[from] = (n[from] ?? 0) + 1\n"
            "return n"
        ),
        says(f"{WEEKEND}, with 2,561 rides."),
        script(
            PARSE + "const x = Array.from({ length: 12 }, (_, i) => i + 1)\n"
            "const count = (rider) => x.map((m) => rides.filter((r) => r.rider === rider && r.minutes >= 1 && r.minutes <= 180 && Number(r.started.slice(5, 7)) === m).length)\n"
            "ui.rides = { data: ['member', 'casual'].map((name) => ({ type: 'bar', name, x, y: count(name) })), layout: {} }"
        ),
        says(CHART.format("plotly.json")),
    ],
    # Starts over each time, and at first shows nothing.
    ("follow", "command"): [
        typed(LOAD + "len(rides), rides.minutes.median()"),
        typed(LOAD + "print(len(rides), rides.minutes.median())"),
        says(LEFT),
        typed(
            LOAD
            + 'days = rides[(rides.rider == "member") & (rides.started.dt.dayofweek > 4)]\n'
            'print(days["from"].value_counts())'
        ),
        says(BUSIEST),
        typed(LOAD + BY_MONTH + 'ui["rides"] = monthly.plot().figure'),
        says(CHART.format("png")),
    ],
    ("follow", "tool"): [
        READ,
        cell(LOAD + 'cache["rides"] = rides\nlen(rides), rides.minutes.median()'),
        says(LEFT),
        cell(
            'rides = cache["rides"]\n'
            'rides[(rides.rider == "member") & (rides.started.dt.dayofweek > 4)]["from"].value_counts()'
        ),
        says(BUSIEST),
        cell(
            'import plotly.express as px\nrides = cache["rides"]\n'
            + BY_MONTH
            + 'ui["rides"] = px.bar(monthly, barmode="group")'
        ),
        says(CHART.format("plotly.json")),
    ],
    ("model", "none"): [
        script("return (await fs.readText('uploads/homes.csv')).slice(0, 400)"),
        says("It's off by about 900 kWh."),
        says("I didn't keep the model."),
    ],
    ("model", "command"): [
        write("fit.py", AS_NUMBERS + f"print({MAE})\n" + USE),
        shell("python fit.py"),
        says("It's off by 445 kWh on average."),
        shell("python fit.py && head -n 3 results/planned.csv"),
        MOST,
    ],
    # Reaches for scikit-learn, then tries to keep more than the cache takes.
    ("model", "tool"): [
        cell("from sklearn.linear_model import LinearRegression"),
        cell(FIT + f'cache["inputs"] = inputs\n{MAE}'),
        cell(FIT + f'cache["fit"] = fit\n{MAE}'),
        OFF,
        cell(FIT.rpartition("old, new")[0] + 'fit = cache["fit"]\n' + USE),
        MOST,
    ],
}


def main():
    hub_library.main(__doc__, TASKS, "hub-python", arms=ARMS, run=trial)


if __name__ == "__main__":
    main()
