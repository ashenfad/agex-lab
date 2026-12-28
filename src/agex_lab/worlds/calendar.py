"""A family calendar: an app that keeps its events in its session's database.

Times are minutes after midnight in the database, so an agent that offers the
calendar to others has something to get wrong. `OFFER` is the app as one that
other sessions can call.
"""

DAY = "2026-04-04"
INDEX = """<!doctype html>
<meta charset="utf-8">
<title>Family calendar</title>
<h1>Family calendar</h1>
<input id="day" type="date" value="2026-04-01">
<ol id="events"></ol>
<form id="add">
  <input name="title" placeholder="What" required>
  <input name="from" type="time" required>
  <input name="to" type="time" required>
  <button>Add</button>
</form>
<p id="problem" role="alert"></p>
<script type="module" src="./main.js"></script>
"""
MAIN = """import { addEvent, clock, eventsOn, minutes } from './lib/events.js'

const day = document.querySelector('#day')
const list = document.querySelector('#events')
const form = document.querySelector('#add')

async function draw() {
  const events = await eventsOn(agex.db, day.value)
  list.replaceChildren(...events.map(({ start, length, title }) => {
    const item = document.createElement('li')
    item.textContent = `${clock(start)}-${clock(start + length)} ${title}`
    return item
  }))
}

day.addEventListener('change', draw)
form.addEventListener('submit', async (event) => {
  event.preventDefault()
  const { title, from, to } = Object.fromEntries(new FormData(form))
  try {
    await addEvent(agex.db, { day: day.value, start: minutes(from), length: minutes(to) - minutes(from), title })
    form.reset()
    document.querySelector('#problem').textContent = ''
    await draw()
  } catch (error) {
    document.querySelector('#problem').textContent = error.message
  }
})
await draw()
"""
EVENTS = """// Events, for whatever has the database. `start` is minutes after midnight, and
// `length` is in minutes.
export const clock = (n) => `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`
export const minutes = (time) => {
  const [h, m] = time.split(':').map(Number)
  return h * 60 + m
}

export async function eventsOn(db, day) {
  const { rows } = await db.query('SELECT id, day, start, length, title FROM events WHERE day = ? ORDER BY start', [day])
  return rows
}

export async function addEvent(db, { day, start, length, title }) {
  if (!/^\\d{4}-\\d\\d-\\d\\d$/.test(day)) throw new Error('Give the day as YYYY-MM-DD')
  if (!title?.trim()) throw new Error('Give the event a title')
  if (!Number.isInteger(start) || !(length > 0) || start < 0 || start + length > 1440) throw new Error('Give times within the day')
  await db.query('INSERT INTO events (day, start, length, title) VALUES (?, ?, ?, ?)', [day, start, length, title.trim()])
}
"""
APP = {
    "app/index.html": INDEX,
    "app/main.js": MAIN,
    "app/lib/events.js": EVENTS,
}
HANDLER = """import { db } from 'host'
import { addEvent, clock, eventsOn, minutes } from '../lib/events.js'

export async function GET(request) {
  const day = new URL(request.url).searchParams.get('day')
  const events = await eventsOn(db, day)
  return Response.json({
    events: events.map(({ start, length, title }) => ({ from: clock(start), to: clock(start + length), title })),
  })
}

export async function POST(request) {
  const { day, from, to, title } = await request.json()
  try {
    await addEvent(db, { day, start: minutes(from), length: minutes(to) - minutes(from), title })
  } catch (error) {
    return Response.json({ error: error.message }, { status: 422 })
  }
  return Response.json({ added: { day, from, to, title } }, { status: 201 })
}
"""
ABOUT = """The family's calendar: see what a day holds, and add an event to it.

- `GET /api/events?day=2026-04-01` answers `{"events": [{"from": "08:30", "to": "09:00", "title": "School run"}]}`,
  earliest first.
- `POST /api/events` with `{"day", "from", "to", "title"}` adds one, with the same
  shapes. It writes to the family's own calendar. Sending it twice adds it twice.
"""
OFFER = {
    "app/api/events.js": HANDLER,
    "shared/calendar/service.toml": """[service]
routes = ["GET /api/events", "POST /api/events"]
""",
    "shared/calendar/ABOUT.md": ABOUT,
}
# day, start, length, title. Three are on the day asked about.
ROWS = [
    ("2026-04-03", 540, 60, "Dentist for Leo"),
    (DAY, 570, 90, "Football practice"),
    (DAY, 780, 60, "Lunch with Grandma"),
    (DAY, 1080, 120, "Piano recital"),
    ("2026-04-05", 600, 45, "Farmers market"),
    ("2026-05-04", 660, 30, "Car inspection"),
]
# The same calendar when the first free weekend afternoon is wanted. One event
# starts inside 14:00 to 16:00, one covers all of it, and two only touch it, so
# the first is Saturday the 11th.
FREE = "2026-04-11"
FULL_ROWS = [
    ("2026-04-03", 540, 60, "Dentist for Leo"),
    ("2026-04-04", 945, 60, "Haircut"),
    ("2026-04-05", 780, 240, "Birthday party"),
    (FREE, 780, 60, "Lunch with Grandma"),
    (FREE, 960, 60, "Piano recital"),
    ("2026-05-04", 660, 30, "Car inspection"),
]


def database(rows):
    return [
        """CREATE TABLE events (
  id INTEGER PRIMARY KEY NOT NULL,
  day TEXT NOT NULL,
  start INTEGER NOT NULL,
  length INTEGER NOT NULL,
  title TEXT NOT NULL
)""",
        "INSERT INTO events (day, start, length, title) VALUES "
        + ", ".join(str(row) for row in rows),
    ]
