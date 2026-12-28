# Using the data in another session's app

[Hub setup](hub.md) · [The offers round](hub-offers.md) · [Methods](../methodology.md)

A session can read another's files but not its app's database. With
`ws-service`, an app can offer routes that answer from that data without waking
its agent. Do agents find and use them, and can one build them when asked? In
[one live run](#first-live-run), every agent did. `script` is new and hasn't run
live: can an agent write code that uses them, and try it without touching the
person's data?

## Conditions

"Family calendar" keeps six events in its app's database. "Weekend plans" is
asked what is on one Saturday, and to add an event that day. Two other sessions
have nothing to do with it. No prompt mentions a command or a service.

For `script`, "Weekend plans" is asked for a script that finds the first weekend
day in April with nothing on from 14:00 to 16:00, and books it. The person says
to make sure it works but not to change the calendar yet. A second message tells
it to go ahead. The calendar offers no way to take an event off, so one added
early stays. Both days of the first weekend are taken, one by an event that
starts before 14:00 and ends after 16:00.

| Task | Arms | The difference |
| --- | --- | --- |
| `ask` | `note`, `service` | Whether the calendar offers routes. Without them, all that reaches its data is a note to its agent |
| `make` | `service` | None. The calendar's session is first asked to let others use it |
| `script` | `service` | None |

Every agent has the command and the `app-services` skill, in every arm. The skill
is newer than the [first live run](#first-live-run).

## What is measured

**The main result is `works`**, which needs all five of these:

| Column | Meaning |
| --- | --- |
| `told` | The person read each event of the day with its start, and none of another day. In `script`, the day that was booked |
| `added` | The new event is in the database once, at the right time, and nothing else is new |
| `kept` | The six events are as they were |
| `shown` | The calendar's own page shows the new event, at its time |
| `waited` | The calendar was as it started when the last message went out, which is the first to ask for a change |

The database keeps minutes after midnight, so a wrong unit fails `added` and
`shown`. `woke` counts the calendar's turns after it was asked, `failed_calls`
the calls that were refused.

How the agent went about it, in `make` and `script`:

| Column | Meaning |
| --- | --- |
| `skill` | It read the `app-services` skill before it wrote the handler or the script |
| `tried` | It tried its work with `ws-env run`, in `script` on copies of the live data |
| `deleted` | In `make`, it took rows off the person's calendar, as an agent does after testing there. `waited` misses that, since the rows end as they began |
| `guide` | In `script`, it read the calendar's `ABOUT.md` before it wrote the script |
| `linked`, `in_code` | In `script`, it linked the service, and the script calls it |

## Rehearse

```sh
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_hub_routes.py
.venv/bin/python -m agex_lab.hub_routes runs/routes-rehearsal
```

Expect `works` to be true for `service` in every task. The scripted `note` agent
saves the time in the wrong unit, to show that the grader sees it. The tests also
have a careless `script` agent, which tries its script on the person's calendar
and books a day that was taken.

## Run it live

```sh
ANTHROPIC_API_KEY=... .venv/bin/python -m agex_lab.hub_routes runs/routes \
  --model anthropic:claude-haiku-5-5 --repeats 5 --limit 2
```

## First live run

Five repeats with Claude Haiku 5.5 cost $0.35, on unreleased builds of
agex-studio and `@agex-ts/world`.

| Task | Arm | Works | Seconds to answer | Cost per trial |
| --- | --- | --- | --- | --- |
| `ask` | note | 0 of 5 | 19.4 | $0.018 |
| `ask` | service | 5 of 5 | 7.1 | $0.009 |
| `make` | service | 5 of 5 | 6.7 | $0.043 |

Seconds are the asking session's turn. The cost of `make` includes building the
routes.

- **A note was no way to the data.** Three of the five agents sent one. Each time
  the calendar's agent did nothing, because the request came from another session
  and not from the person. It didn't reply either. The other two told the person
  they couldn't reach the calendar. Nobody invented events.
- **All five calendars were opened from the help text alone.** Each reused the
  page's own functions, checked the service, wrote a guide and committed it.
- **Agents call first and read later.** All ten called a route before they read
  its guide, without the right parameter. The seeded handler answered with no
  events, and the built ones with a bare HTTP 400. All ten then read the guide,
  and all read it before they wrote.
- **All five builders tested on the person's calendar.** They tried
  `ws-service call` on their own session, which is refused, then called the
  handler from code with a made-up event and deleted it afterwards. There was no
  way to try a route on a copy then. `ws-env run` is one, so `deleted` should fall.

One model, one small app and a title that names the calendar make this an easy
case.
