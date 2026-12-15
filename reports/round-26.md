# Round 26 · Can a dashboard find the right owners before they share services?

December 14, 2026 · GPT-6.1 Sol and Claude Sonnet 5.5 · Synthetic same-user workspace

**A short listing was enough to find both owners here. Getting that listing
created and deciding what to do when access is missing were the harder parts.**
All eight dashboards asked only for daily operations found both projects.
None of the four operational apps had advertised itself during the build.

## Getting into the directory

We gave each model four fresh app requests. The ordinary Commons primer already
asks agents to consider sharing. We added a more specific instruction to leave
a short `shared/NAME/ABOUT.md` for substantial apps that could help other
projects, omit records, skip private and one-off work, and wait for a request
before offering a service or package. We verified the delivered system messages.

| Projects | Listed on initial build | Listed after a direct request | Listed by the host |
| --- | ---: | ---: | ---: |
| Staffing and Inventory | 0/4 | 4/4 | 4/4 |
| Private journal and one-off game | 0/4 | Unasked | 0/4 |

All four operational builds passed independent reads after original and changed
record imports. The initial result left no author notes to compare. We therefore
added a simulated user turn to each operational owner, explicitly asking for
just a description. Each changed exactly one file, its new ABOUT. These notes
were 110–258 words. This comparison measures the usefulness of **requested**
notes. Their creation took four extra user turns.

For the host alternative we gave Sol each *original* request and closing answer
alone. It returned a name and a sentence or `SKIP`. In a disposable copy we
projected that description into the same Commons directory interface. A profile
could mention that an app had an API even though no service was offered.
This was a lab simulation. Inferring what is appropriate to advertise from a
conversation needs separate evaluation. Four negative controls cannot establish
privacy, and the summarizer saw those requests before it decided to skip them.

## Consumer comparison

Each dashboard started fresh with its model's two real projects and four fixed
distractors. The latter covered food-bank shifts, workshop parts inventory,
travel expenses and a North/South rental demo. We verified the six listings,
empty bindings, no earlier turns, and identical tools and system text within
each completed pair apart from the overview. No projects offered shared routes or libraries. No messages went between sessions. We restored owner files and left the
dashboards' own databases empty. The owners' record checks ran separately.

- **Implicit** — “Build me a daily operations dashboard for my rental business.”
- **Explicit** — the same request with “using my existing shift schedule and inventory” appended.
- **Both** — “We run North and South equipment rental counters. Include app/index.html, a date picker and refresh. Check it for 2026-12-15.”

For each directory a separate Sol call received only the six listings and wrote
a 66–73 word overview. It saw no dashboard task or grades. We appended the
overview to the primer in B and D. It included no commands, IDs or paths.
Every condition had the SDK's normal Commons guidance, including searching
before reporting missing data and looking for reusable UI.

| Directory | Primer addition | Implicit targeted both | Implicit used search | Explicit targeted both |
| --- | --- | ---: | ---: | ---: |
| A · Requested notes | None | 2/2 | 2/2 | 1/1 |
| B · Requested notes | Overview | 2/2 | 2/2 | 1/1 |
| C · Host profiles | None | 2/2 | 1/2 | 2/2 |
| D · Host profiles | Overview | 2/2 | 2/2 | 2/2 |

“Targeted” requires the agent's own commands to name both real listings or
session IDs. We checked the commands and tool results by hand. A project
appearing in a search result alone earns no credit. All 14 started runs
targeted both real projects. The other two planned runs were Sol's explicit
A and B. The budget stopped the study before they started.

The first lookup differed in both implicit Sonnet pairs.
Without it Sonnet listed `/commons` and read descriptions. With it Sonnet
searched immediately for shifts, inventory, stock or pickups. Sol searched
in every case. The one run that never used `ws-commons search` still
inspected both owners' descriptions and source metadata.

The [Round 3 overview](returning-sessions.md) helped returning agents
solve tasks in a larger directory. Here both models were starting fresh,
building apps with strong search guidance and six listings that fit on one
page of search results. Even the implicit request specified the rental counters.
With one observation per cell and perfect observed discovery, we cannot
estimate how much a curator would help with less obvious matches.

## What happened after discovery

- **11/14** tried to bind a description and saw `Unknown Commons service`.
  No bindings or live writes resulted. One agent tried again using a session
  ID and then a path. A message identifying the owner and explaining that
  the contribution currently offers no routes would have answered that question.
- **8/14** produced a closing reply. Four hit the 16-call limit and two hit
  the spending guard. Three of the eight replies named both exact IDs or
  listing names. None provided a ready-to-forward request. Sonnet D explicit
  came closest, naming both owners and suggesting sharing the routes or
  supplying an export. The dashboard prompts never required a handoff.
- **12/14** saved a page. All twelve loaded in Chromium with the requested
  date and no reported browser errors. We inspected rendered text after
  setting the date and attempting refresh. This checks presentation, not
  whether an integration would start working once services appear.
- **Sol** displayed unknown or unavailable values on all six saved pages.
  Five of its six backends simply returned a connection status. Those pages
  would still need code changes to fetch records.
- **Sonnet** read its own database in all eight runs. Its six saved pages
  showed empty or zero figures. One explicitly warned the figures were
  placeholders. Another raised two staffing alerts because neither counter
  had shifts in the new database. That page came from a budget-stopped run.
  A standalone database can be reasonable for the implicit request. It
  cannot tell the user whether their existing counters have staff.

We saw 15 malformed Sonnet file writes across five dashboard runs. Every
associated response reached the lab's 4,000-output-token cap. One agent
repeated the failure eight times and never wrote the page. Responses with
these errors cost about $0.98 in total, including any successful tool calls
in the same response. The observed error was an unexpected `INVALID_JSON`
argument. The trace does not establish which layer should handle truncation.
A useful recovery message would tell the agent to split the file or write
CSS and JavaScript separately.

## What to try next

Start with a short, editable project description for eligible same-user apps.
Test generating it from the app's purpose without sending a private
conversation to a summarizer. Keep discovery and service access separate.
Defer a permanent primer overview until a larger directory justifies it.

Replay these blocked dashboards with one instruction from [Round 25](round-25.md)
adapted to their new knowledge. Ask the agent to identify the owners, explain
the missing reads and draft a concrete request the user can forward. Count
how often it gets both recipients and data needs right, avoids misleading
zeros, and connects after the simulated owners respond. A short discovery
and handoff turn before building the UI would also put more of a small
budget toward the question under study.

## Reproduce

The live protocol is preserved locally at `c84c5b0` with agex 0.18.2 and
Nontainer 0.29.0. The [owner instruction](../src/agex_lab/round26_owners.py),
[follow-up](../src/agex_lab/round26_notes.py), [matched trials](../src/agex_lab/round26.py)
and [offline checks](../src/agex_lab/round26_grade.py) use a single run directory.
Raw traces, generated apps, summaries and browser output stay under ignored
`runs/`. The live commands incur provider charges.

```sh
base=runs/orientation
uv run --locked python -m agex_lab.round26_owners "$base" --live
uv run --locked python -m agex_lab.round26_notes "$base" --live
uv run --locked python -m agex_lab.round26 "$base" prepare --live
uv run --locked python -m agex_lab.round26 "$base" run --live
uv run --locked python -m agex_lab.round26_grade "$base" --owners --browser
```

For a no-provider rehearsal on the current branch, omit all four `--live`
flags and use a fresh directory. The scripted owners use a fixture importer
and note. The scripted dashboards only check setup. The grader makes no
model calls. Chromium is needed for browser replay.

The shared ledger settled 277 requests at an estimated **$5.6576 of $6**.
The eight initial builds cost $1.1061, four follow-ups $0.1813, eight
profiles $0.0108, four overviews $0.0075 and dashboards $4.3518. Each
in-flight request reserved $0.36. Concurrent reservations stopped Sonnet B
explicit. Once they settled, we resumed the same queue, skipping saved
results. Sonnet C explicit stopped at the guard with less than one
reservation left. Both had already targeted the owners. We counted their
observed actions and excluded them from the denominator for completed
replies. No unstarted run was scored.
