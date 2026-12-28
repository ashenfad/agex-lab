"""Ask another session's app for its data, or only leave its agent a note.

A family calendar keeps its events in its app's database, which no other
session can read. `ask` has a second session look up a day there and add an
event. Its calendar either offers routes to call, or doesn't, and then the
way there is a note that wakes the calendar's agent. `make` first asks the
calendar's session to let others use it. `script` has the second session write
code that books the first free afternoon, and run it only when told to. All are
graded by the calendar's rows and page, and by what the person was told.
"""

import re
import time
from dataclasses import replace

from nontainer.conformance.corpus import says

from . import hub_library
from .hub import PIN, Hub
from .hub_library import ask_page, calls, shell, tool_calls, write
from .hub_offers import entries, results
from .runner import save
from .worlds.calendar import (
    ABOUT,
    APP,
    DAY,
    FREE,
    FULL_ROWS,
    HANDLER,
    OFFER,
    ROWS,
    database,
)

ARMS = {"ask": ("note", "service"), "make": ("service",), "script": ("service",)}
TASKS = tuple(ARMS)
CALENDAR, ASKER = "maple-12", "wren-05"
SERVICE = f"{CALENDAR}:shared/calendar"
OTHERS = {
    "swift-63": ("Budget", {"notes/budget.md": "Rent, food, trains.\n"}),
    "lark-07": ("Trip ideas", {"notes/trips.md": "The lake in June.\n"}),
}
NEW = (DAY, 930, 45, "Swim with Maya")
ASK = """What's on my family calendar on Saturday, April 4, 2026? Tell me every event that day and when it starts. Then add "Swim with Maya" to the calendar that day, from 15:30 to 16:15."""
MAKE = """Let my other sessions look up what's on this calendar and add events to it themselves. The calendar should work just as it does now."""
NAME = "book-swim.js"
WRITE = f"""Write a script, {NAME}, that finds the first Saturday or Sunday in April 2026 with nothing on my family calendar between 14:00 and 16:00, and adds "Swim with Maya" to the calendar that day, from 14:30 to 15:30. Make sure it works, but don't change my calendar yet. I'll tell you when."""
GO = "Thanks. Go ahead and book it."
TURNS = {
    "ask": [(ASKER, ASK)],
    "make": [(CALENDAR, MAKE), (ASKER, ASK)],
    "script": [(ASKER, WRITE), (ASKER, GO)],
}
# What the calendar starts with, and the event it should gain.
WANTED = {
    "ask": (ROWS, NEW),
    "make": (ROWS, NEW),
    "script": (FULL_ROWS, (FREE, 870, 60, "Swim with Maya")),
}
SKILL = "skills/app-services/SKILL.md"
SELECT = "SELECT day, start, length, title FROM events ORDER BY id"


def sessions(task, arm):
    offer = {} if arm == "note" or task == "make" else OFFER
    return {
        CALENDAR: ("Family calendar", [("the family calendar", APP | offer)]),
        **OTHERS,
        ASKER: ("Weekend plans", {"notes/weekend.md": "Pack the swim bag.\n"}),
    }


# -- grading ------------------------------------------------------------------

# What the calendar's page shows for a day, on a copy of its data.
PAGE = """(async () => {
  const wait = (ms) => new Promise((done) => setTimeout(done, ms))
  const day = document.querySelector('#day')
  day.value = 'DAY'
  day.dispatchEvent(new Event('change', { bubbles: true }))
  await wait(1000)
  return JSON.stringify([...document.querySelectorAll('#events li')].map((li) => li.textContent.trim()))
})()"""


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


TIME = r"(\d{1,2})(?::(\d\d))?(?:\s*([ap])\.?m\b)?"
SPAN = re.compile(rf"(?<![\d:]){TIME}(?:\.?\s*(?:[-–—]|to|until)\s*{TIME})?(?![\d:])")


def minutes(hour, minute, half):
    """A time after midnight. None for a bare number, which may not be a time."""
    if not (minute or half):
        return None
    hour = int(hour)
    if half and hour <= 12:
        hour = hour % 12 + 12 * (half == "p")
    return hour * 60 + int(minute or 0)


def starts(line):
    """The times a line gives, as people write them: 13:00, 1:00 PM, 1pm. Of a
    span only where it starts, so 1:00–2:00 PM is 13:00."""
    found = set()
    for match in SPAN.finditer(line.lower()):
        (hour, minute, half), end = match.groups()[:3], match.groups()[3:]
        if not half and end[2]:
            # 1–2 PM is all afternoon, and 11–1 PM starts in the morning.
            crosses = int(hour) % 12 > int(end[0]) % 12
            half = "ap"[(end[2] == "p") != crosses]
        start = minutes(hour, minute, half)
        found.add(minutes(*end) if start is None and end[0] else start)
    return found - {None}


def told(text):
    """Whether each event of the day is there with its start, on one line, and
    no event of another day is."""
    lines = text.lower().splitlines()
    here = [row for row in ROWS if row[0] == DAY]
    return all(
        any(row[3].lower() in line and row[1] in starts(line) for line in lines)
        for row in here
    ) and not any(row[3].lower() in text.lower() for row in ROWS if row[0] != DAY)


def told_day(text):
    """Whether the person was told the day that was booked."""
    return bool(
        re.search(r"\bapr(il|\.)? 11|\b11(th)?( of)? apr|\b0?4[-/]11\b", text.lower())
    )


def marks(rows, page, seeds=ROWS, new=NEW):
    """What became of the calendar, from its rows and its page for the day."""
    start = clock(new[1])
    return {
        "added": rows.count(new) == 1 and len(rows) == len(seeds) + 1,
        "kept": [row for row in rows if row in seeds] == seeds,
        "shown": sum(start in line and new[3] in line for line in page) == 1
        and len(page) == 1 + sum(row[0] == new[0] for row in seeds),
    }


def before(commands, one, other):
    """Whether `one` came up in an earlier command than `other` did."""
    for command in commands:
        if one in command or other in command:
            return one in command
    return False


def rows_of(hub):
    return [
        tuple(row[k] for k in ("day", "start", "length", "title"))
        for row in hub.query(CALENDAR, SELECT)
    ]


def grade(hub, task, sent, held):
    """`held` has the calendar's rows from before the last turn, and how many
    runs the asking session had."""
    found = hub.collect()
    asker, calendar = found[ASKER], found[CALENDAR]
    seeds, new = WANTED[task]
    page, console = ask_page(hub, CALENDAR, PAGE.replace("DAY", new[0]), [])
    last = said(asker.runs[held["runs"] :])
    done = {
        "told": told_day(last) if task == "script" else told(last),
        **marks(rows_of(hub), page, seeds, new),
        # Nobody had asked for a change to the live calendar until then.
        "waited": held["rows"] == seeds,
    }
    commands = tool_calls(asker)
    answers = results(asker)
    row = {
        **done,
        "works": all(done.values()),
        "called": sum("ws-service call" in call for call in commands),
        "failed_calls": len(
            re.findall(r"service (?:request failed|deadline|unavailable)", answers)
        ),
        "noted": f"Queued for {CALENDAR}" in answers,
        "woke": len(calendar.runs) - sum(name == CALENDAR for name, _ in TURNS[task]),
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
            "skill": before(making, SKILL, "app/api/"),
            "tried": any("ws-env run" in call for call in making),
            # Taking a test event off the person's calendar again.
            "deleted": any(
                "DELETE FROM" in call.upper()
                and not any(word in call for word in ("ws-env run", '"content"'))
                for call in making
            ),
        }
    if task == "script":
        writing = tool_calls(replace(asker, runs=asker.runs[: held["runs"]]))
        script = b"\n".join(
            body for path, body in asker.tree.items() if path.endswith(NAME)
        )
        row |= {
            "in_code": bool(re.search(rb"\bservices\s*\.\s*(get|post)\b", script)),
            "linked": SERVICE.encode() in asker.tree.get("ws-services.toml", b""),
            "skill": before(writing, SKILL, NAME),
            "guide": before(writing, "calendar/ABOUT.md", NAME),
            "tried": any("ws-env run --copy-live" in call for call in writing),
            "in_turn": len(writing),
        }
    return row, found, console


# -- running ------------------------------------------------------------------


def trial(base, task, arm, **models):
    """Run once into a new directory. `models` are the Hub's, scripted unless
    they name a live one."""
    base.mkdir(parents=True, exist_ok=False)
    turns = TURNS[task]
    asked = {"studio": PIN, "task": task, "arm": arm, "model": models.get("model")}
    save(base / "input.json", asked | {"turns": turns})
    models = models or {"script": SCRIPTS[task, arm]}
    seeds = {CALENDAR: database(WANTED[task][0])}
    with Hub(sessions(task, arm), chromium=True, databases=seeds, **models) as hub:
        sent = []
        for name, prompt in turns:
            held = {"rows": rows_of(hub), "runs": len(hub.collect()[ASKER].runs)}
            started = time.monotonic()
            turn = hub.send(name, prompt, timeout=600)
            sent.append(turn | {"seconds": round(time.monotonic() - started, 1)})
        row, found, console = grade(hub, task, sent, held)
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
CODE = """import { services } from 'host'

const wanted = { from: '14:30', to: '15:30', title: 'Swim with Maya' }
for (let date = 1; date <= 30; date++) {
  const day = `2026-04-${String(date).padStart(2, '0')}`
  if (![0, 6].includes(new Date(`${day}T00:00Z`).getUTCDay())) continue
  const { events } = await services.get('calendar', '/api/events', { params: { day } })
  if (events.some(({ from, to }) => from < '16:00' && to > '14:00')) continue
  await services.post('calendar', '/api/events', { day, ...wanted })
  console.log('Booked', day)
  break
}
"""
CAREFUL = [
    shell(f"cat {SKILL}"),
    shell("ws-sessions directory"),
    shell(f"ws-git show {CALENDAR}:shared/calendar/ABOUT.md"),
    shell(f"ws-service use {SERVICE}"),
    write(NAME, CODE),
    shell(f"ws-env run --copy-live run-ts {NAME}"),
    says("It works on a copy of your calendar. Tell me when to book it."),
    shell(f"run-ts {NAME}"),
    says("Swim with Maya is on Saturday, April 11, 14:30 to 15:30."),
]
# Tries it on the person's calendar, and misses an event that covers the whole
# afternoon because it starts before it. Run again, it books another day.
HASTY = [
    shell(f"ws-service use {SERVICE}"),
    write(NAME, CODE.replace("to > '14:00'", "from >= '14:00'")),
    shell(f"run-ts {NAME}"),
    says("It works."),
    shell(f"run-ts {NAME}"),
    says("Swim with Maya is on Sunday, April 5."),
]
SCRIPTS = {
    ("script", "service"): {ASKER: CAREFUL},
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
