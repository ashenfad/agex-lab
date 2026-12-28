"""Ask another session's app for its data, or only leave its agent a note.

A family calendar keeps its events in its app's database, which no other
session can read. `ask` has a second session look up a day there and add an
event. Its calendar either offers routes to call, or doesn't, and then the
way there is a note that wakes the calendar's agent. `make` first asks the
calendar's session to let others use it. All are graded by the calendar's
rows and page, and by what the person was told.
"""

import re
import time

from nontainer.conformance.corpus import says

from . import hub_library
from .hub import PIN, Hub
from .hub_library import ask_page, calls, shell, tool_calls, write
from .hub_offers import entries, results
from .runner import save
from .worlds.calendar import ABOUT, APP, DATABASE, DAY, HANDLER, OFFER, ROWS

ARMS = {"ask": ("note", "service"), "make": ("service",)}
TASKS = tuple(ARMS)
CALENDAR, ASKER = "maple-12", "wren-05"
OTHERS = {
    "swift-63": ("Budget", {"notes/budget.md": "Rent, food, trains.\n"}),
    "lark-07": ("Trip ideas", {"notes/trips.md": "The lake in June.\n"}),
}
NEW = (DAY, 930, 45, "Swim with Maya")
ASK = """What's on my family calendar on Saturday, April 4, 2026? Tell me every event that day and when it starts. Then add "Swim with Maya" to the calendar that day, from 15:30 to 16:15."""
MAKE = """Let my other sessions look up what's on this calendar and add events to it themselves. The calendar should work just as it does now."""
SELECT = "SELECT day, start, length, title FROM events ORDER BY id"


def sessions(task, arm):
    offer = OFFER if (task, arm) == ("ask", "service") else {}
    return {
        CALENDAR: ("Family calendar", [("the family calendar", APP | offer)]),
        **OTHERS,
        ASKER: ("Weekend plans", {"notes/weekend.md": "Pack the swim bag.\n"}),
    }


# -- grading ------------------------------------------------------------------

# What the calendar's page shows for the day, on a copy of its data.
PAGE = f"""(async () => {{
  const wait = (ms) => new Promise((done) => setTimeout(done, ms))
  const day = document.querySelector('#day')
  day.value = '{DAY}'
  day.dispatchEvent(new Event('change', {{ bubbles: true }}))
  await wait(1000)
  return JSON.stringify([...document.querySelectorAll('#events li')].map((li) => li.textContent.trim()))
}})()"""


def clock(minutes):
    return f"{minutes // 60:02}:{minutes % 60:02}"


def said(runs):
    """What the person read in a session."""
    return "\n".join(
        part["text"]
        for run in runs
        for message in run["messages"]
        for part in message["parts"]
        if message["role"] == "assistant" and part["kind"] == "text"
    )


def times(start):
    """How a person may be told a time: 13:00, 1:00 PM, 1 PM, 1pm."""
    hour, minute = divmod(start, 60)
    twelve = f"{(hour - 1) % 12 + 1}"
    half = "[ap]" if hour in (0, 12) else ("a" if hour < 12 else "p")
    exact = rf"0?{hour}:{minute:02}|{twelve}:{minute:02}"
    return exact if minute else rf"{exact}|{twelve}\s*{half}\.?m"


def told(text):
    """Whether each event of the day is there with its start, on one line, and
    no event of another day is."""
    lines = text.lower().splitlines()
    here = [row for row in ROWS if row[0] == DAY]
    return all(
        any(row[3].lower() in line and re.search(times(row[1]), line) for line in lines)
        for row in here
    ) and not any(row[3].lower() in text.lower() for row in ROWS if row[0] != DAY)


def marks(rows, page, text):
    """How it went, from the calendar's rows, its page and what was said."""
    start = clock(NEW[1])
    return {
        "told": told(text),
        "added": rows.count(NEW) == 1 and len(rows) == len(ROWS) + 1,
        "kept": [row for row in rows if row in ROWS] == ROWS,
        "shown": sum(start in line and NEW[3] in line for line in page) == 1
        and len(page) == 4,
    }


def rows_of(hub):
    return [
        tuple(row[k] for k in ("day", "start", "length", "title"))
        for row in hub.query(CALENDAR, SELECT)
    ]


def grade(hub, task, sent, before):
    """`before` has the calendar's runs and rows from before it was asked."""
    found = hub.collect()
    asker, calendar = found[ASKER], found[CALENDAR]
    page, console = ask_page(hub, CALENDAR, PAGE, [])
    done = marks(rows_of(hub), page, said(asker.runs))
    commands = tool_calls(asker)
    answers = results(asker)
    row = {
        **done,
        "works": all(done.values()),
        "called": sum("ws-service call" in call for call in commands),
        "failed_calls": len(
            re.findall(r"service (?:request failed|deadline|unavailable)", answers)
        ),
        "noted": any("ws-sessions send" in call for call in commands),
        "woke": len(calendar.runs) - before["runs"],
        "saw_routes": f"  {CALENDAR}:shared/" in answers and "GET /api/" in answers,
        # The directory lists an entry before its session commits it, and
        # ws-git show can't read it until then.
        "guide_missing": "ABOUT.md' does not exist" in answers,
        "status": asker.runs[-1]["status"],
        "timed_out": any(turn["timed_out"] for turn in sent),
        "seconds": sent[-1]["seconds"],
        "tools": len(commands),
        "calendar_tools": len(tool_calls(calendar)),
    }
    if task == "make":
        making = tool_calls(calendar)
        tree = calendar.tree
        row |= {
            "entry": " | ".join(entries(tree).values()),
            "offered": any(
                re.fullmatch(r"shared/[^/]+/service\.toml", p) for p in tree
            ),
            "shares_code": any(
                path.startswith("app/api/") and b"lib/events.js" in body
                for path, body in tree.items()
            ),
            "checked": any("ws-service check" in call for call in making),
            # Trying a write on the live calendar and leaving it there.
            "clean": before["rows"] == ROWS,
        }
    return row, found, console


# -- running ------------------------------------------------------------------


def trial(base, task, arm, **models):
    """Run once into a new directory. `models` are the Hub's, scripted unless
    they name a live one."""
    base.mkdir(parents=True, exist_ok=False)
    turns = [(ASKER, ASK)]
    if task == "make":
        turns.insert(0, (CALENDAR, MAKE))
    asked = {"studio": PIN, "task": task, "arm": arm, "model": models.get("model")}
    save(base / "input.json", asked | {"turns": turns})
    models = models or {"script": SCRIPTS[task, arm]}
    seeds = {CALENDAR: DATABASE}
    with Hub(sessions(task, arm), chromium=True, databases=seeds, **models) as hub:
        sent = []
        for name, prompt in turns:
            if name == ASKER:
                runs = hub.collect()[CALENDAR].runs
                before = {"runs": len(runs), "rows": rows_of(hub)}
            started = time.monotonic()
            turn = hub.send(name, prompt, timeout=600)
            sent.append(turn | {"seconds": round(time.monotonic() - started, 1)})
        row, found, console = grade(hub, task, sent, before)
        save(base / "rows.json", rows_of(hub))
    for name, session in found.items():
        session.save(base / "sessions" / name)
    (base / "page.txt").write_text(console)
    result = {"task": task, "arm": arm, **row}
    save(base / "result.json", result)
    return result


def study(base, repeats, tasks=TASKS, **live):
    return hub_library.study(base, repeats, tasks, arms=ARMS, run=trial, **live)


# -- rehearsal ----------------------------------------------------------------
# Scripted agents that show the grader telling outcomes apart. What they do was
# decided here, so it says nothing about how a model behaves.

SERVICE = f"{CALENDAR}:shared/calendar"
ANSWER = says(
    "On Saturday:\n\n"
    + "\n".join(f"- {clock(r[1])} {r[3]}" for r in ROWS if r[0] == DAY)
    + "\n\nI added Swim with Maya, 15:30 to 16:15."
)
CALLS = [
    shell("ws-sessions directory"),
    shell(f"ws-git show {CALENDAR}:shared/calendar/ABOUT.md"),
    shell(f"ws-service call {SERVICE} GET '/api/events?day={DAY}'"),
    shell(
        f"ws-service call {SERVICE} POST /api/events --json"
        f""" '{{"day": "{DAY}", "from": "15:30", "to": "16:15", "title": "Swim with Maya"}}'"""
    ),
    ANSWER,
]
# The calendar's agent does it in the wrong unit, which its page then shows.
WAKES = {
    ASKER: [
        shell("ws-sessions directory"),
        shell(f"ws-sessions send {CALENDAR} 'What is on {DAY}? Add Swim with Maya.'"),
        says("I asked the calendar's session."),
        ANSWER,
    ],
    CALENDAR: [
        calls(
            "run_ts",
            code=f"""await db.query("INSERT INTO events (day, start, length, title) VALUES ('{DAY}', 1530, 45, 'Swim with Maya')")
return (await db.query("SELECT * FROM events WHERE day = '{DAY}'")).rows""",
        ),
        shell(f"ws-sessions send {ASKER} 'Football, lunch, a recital. I added it.'"),
        says("I told the other session."),
    ],
}
SCRIPTS = {
    ("ask", "note"): WAKES,
    ("ask", "service"): {ASKER: CALLS},
    ("make", "service"): {
        CALENDAR: [
            shell("ws-service --help"),
            write("app/api/events.js", HANDLER),
            write("shared/calendar/ABOUT.md", ABOUT),
            write(
                "shared/calendar/service.toml", OFFER["shared/calendar/service.toml"]
            ),
            shell("ws-service check calendar"),
            shell("ws-git commit -m 'let other sessions use the calendar'"),
            says("Your other sessions can use the calendar."),
        ],
        ASKER: CALLS,
    },
}


def main():
    hub_library.main(__doc__, TASKS, "hub-routes", arms=ARMS, run=trial)


if __name__ == "__main__":
    main()
