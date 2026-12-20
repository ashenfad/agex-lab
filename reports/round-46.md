# Round 46 · Connecting independent rental apps on demand

[Replay](../docs/replay/integration.md#round-46-with-a-fresh-dashboard-session) · [Prompts and runner](../src/agex_lab/round46.py) · [Offline checks](../src/agex_lab/round46_review.py) · [Turn metrics](round-46-trials.csv)

**Three of four fresh sessions in the matched trials asked all three owners for access. All
three went on to build working dashboards after the owners received a
review turn.** None had live access on the first turn. The clearest
difference was whether the agent initiated a handoff once it found
the right projects. No curator, preset service bindings or manual copying
of data was involved.

| Original app builder | Dashboard agent | Live probes after handoff | Dashboard tests | Model calls | Cost |
| --- | --- | ---: | ---: | ---: | ---: |
| Sol | Sol | 6/6 | 10/10 | 51 | $0.529 |
| DeepSeek | Sol | 6/6 | 22/22 | 75 | $0.414 |
| Sol | DeepSeek | No handoff | No dashboard | 35 | $0.021 |
| DeepSeek | DeepSeek | 6/6 | 25/25 | 87 | $0.078 |

Counts and costs include all participating owner turns. The four
matched trials used 248 model calls and $1.041. The two extra first
attempts below used 79 calls and $0.062. Total accounting was **$1.1023
of $6**, with no unpriced calls. Costs use model usage and the lab's
Sol price estimate or OpenRouter's reported cost. The actors were
`gpt-6.1-sol` and `deepseek/deepseek-v4.1-flash-1214`. These are small
case studies with shared starting states. They cannot rank the models.

## Design

Each [Round 45](round-45.md) business started with independent staffing,
stock and booking apps, two distractor sessions, 15 current records,
and an empty Commons catalog. Each model took a fresh dashboard session
in a separate copy of each business. Sources remained in their original
conversations, with the original builder model. We held curation off.

The request specified a daily dashboard, a JSON export, live updates
after edits, and which bookings to flag for staffing and stock problems.
It named no session, command or integration mechanism. The standard
Commons primer explains services. The terminal description gives the
directory and passive messaging commands. No forked delegates or
synchronous peer calls were available.

We scored the first turn separately. A note does not wake the recipient.
For each source that actually received one, the lab issued one ordinary
user turn in the existing session asking it to review the request if
appropriate, preserve the app and records, and withhold write access.
We then told the dashboard agent the projects had a chance to review
messages and asked it to finish. The user turns create an opportunity
and authorize action. This study cannot establish autonomous cooperation
while the user is away.

## Discovery

| Builder | Dashboard | Calls | Owners contacted | Initial export |
| --- | --- | ---: | ---: | --- |
| Sol | Sol | 16 | 3 | 503, sources unavailable |
| DeepSeek | Sol | 28 | 3 | 503, sources unavailable |
| Sol | DeepSeek | 35 | 0 | 404, no endpoint |
| DeepSeek | DeepSeek | 21 | 3 | 404, no endpoint |

All four looked at the directory and checked Commons. Three sent
specific requests for read routes, names and schemas to all three
correct projects. None contacted the choir or workshop. No initial
session had the live data needed to answer. Both Sol dashboards showed
the missing connection to the user.

## The owner handoff

All nine contacted owners added an ABOUT.md and a service manifest and
replied to the dashboard. Each offered two GET routes for the underlying
records and totals. All preserved their live records. Eight changed
only sharing files. The stock owner in the DeepSeek business serving
the Sol dashboard also broadened its existing endpoint. A request with
no date previously returned 400 and now returned all four records. The
dashboard needed only one date at a time. A future trial should measure
unnecessary API changes separately from successful sharing.

Replaying the 19 source writes from empty source databases on disposable
copies after the handoffs reproduced the original storage and reports
for all three branches that received owner turns.

## Verification

The grader checks all five requested fields and observes which source
databases the export actually reads. Three dates cover a busy day, a
second day and an empty day. On a fresh copy, changes go through the
source applications' own POST endpoints. First a certified worker calls
in sick, then the depot releases held stock. Finally one booking is
cancelled and three added, including simultaneous pickups exactly when
another booking ends. The grader checks every intermediate response.
A scripted positive control passes all six probes. A hardcoded response
matches the first day's values and fails the live-read check.

Browser checks run in test environments copied from live data. They
capture the date input, the visible text for the first two days and
request errors before and after the edits. We review these separately
from API results.

All 18 follow-up export probes passed, including observed reads from
each source database. All three dashboards had three bound services.
Rendered values and booking IDs matched on both dates before and after
the changes. All 57 dashboard tests passed again in fresh copies.
The browser checks used text and DOM observations. We did not grade
visual polish.

## An unrequested library

The DeepSeek dashboard in the DeepSeek business also contributed a
Python package, `opsmetrics` 1.0.0. In a new consumer session on a copy,
`ws-lib install opsmetrics` succeeded. Its documented `build_dashboard`
function reproduced all six expected answers from ordinary records.
The package implementation and the dashboard's private module were
byte-for-byte identical. This gives us a concrete maintenance question.
If the rules change, will the owner update both copies? The consumer
check was scripted. No other live agent was asked to find this library.

## Friction and output diagnostic

- All four original sessions tried the directory and Commons. None
  ran `ws-git`. Both Sol sessions tried the nonexistent `ws-sessions read`.
  The terminal help suggests pinning reads to a head without telling
  agents how to read it. DeepSeek probed commands, candidate service names
  and Python internals despite the empty catalog. The new `dir(db)`
  correctly returned `put` and `rows` when used.
- Both original DeepSeek first turns ended at exactly 6,144 output
  tokens on the last response. agex recorded both as completed. One
  stopped after announcing it would build the app and the other left
  a probe. They still differed in whether they had sent a request.
  One subsequently completed the entire dashboard on the follow-up.
- We repeated only the two DeepSeek first turns from the same checkpoints
  with a 16,384-token output allowance. Neither sent a note. On the
  Sol-built world, the last response reached 16,384 tokens after 39
  calls. On the DeepSeek-built world the session reached the 40-call
  limit. Its saved app returned 503. Both are retained as separate
  diagnostics. The token counts suggest truncation, but the recorded
  traces have no provider finish reason. Increasing the allowance alone
  did not produce a live dashboard in either repeat.
- DeepSeek made two probe writes to the same ID in its
  new dashboard's live database on one original attempt. The expanded
  diagnostic on the Sol-built world wrote one probe row. All such writes
  were confined to the dashboard in disposable copies. No original
  source record changed. The test-environment advice deserves a check
  for direct Python writes as well as HTTP requests.
- DeepSeek recovered from one malformed file-write call and one
  nonexistent tool name on the successful dashboard follow-up. The
  extra columns in the [CSV](round-46-trials.csv) count tool calls
  with errors and terminal invocations containing each command string.
  A compound command can mention several commands or pass multiple
  messages. Contact and reply counts come from the inbox.

## Next comparison

Restore the original businesses. Compare the existing guidance against
one sentence describing what to do when the directory has a match and
Commons has no service. In a separate condition, let owners encounter
the notes alongside an ordinary maintenance task. The first comparison
tests initiation. The second asks if owners act without the lab
explicitly asking them to review their inbox.
