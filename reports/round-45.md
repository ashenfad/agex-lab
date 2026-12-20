# Round 45 · Independent applications before integration

[Replay guide](../docs/replay/integration.md#round-45-with-independent-applications) · [Turn metrics](round-45-trials.csv)

## Results

Both rental companies finished with three functioning apps, 15 current
records and seven independent points in time that we can restore. Each
company had **an empty Commons catalog** when inspected from another
session. Sol searched Commons when starting each of its three apps.
DeepSeek checked available services during inventory and bookings and
looked up the session directory while building bookings. None of the six
apps contributed an ABOUT.md, service or package. These were separate
projects with separate data even when the agents looked for prior work.

| Builder | Completed turns | Model calls | Tool calls | Browser calls | Authored tests passed | Cost of completed turns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.1 Sol | 8 | 72 | 75 | 8 | 8/8 | $0.454 |
| DeepSeek V4.1 Flash 1214 | 7 | 107 | 134 | 21 | 17/17 | $0.089 |

The table includes Sol's original booking submission and a corrective
turn. It excludes an interrupted DeepSeek inventory attempt. OpenRouter
returned a 502 after ten priced requests on that attempt. We retried
from the preceding checkpoint. Across all 190 requests, the ledger
recorded $0.556 in priced usage including the interruption and retained
a $0.48 reserve for the request with missing usage. The upper bound
was $1.036 against a combined $6 budget.

### Verification and friction

- **13 of 14 requests passed on first completed delivery.** Sol reported
  the aggregate as `deposit` instead of `deposits`. Three daily totals
  checks failed. A follow-up in the original conversation fixed it in
  five calls for $0.022. We retained the initial turn and its imported data.
- **180/180 checks passed across the 14 accepted checkpoints.** Replaying
  all 19 writes per company against the final apps reproduced both the
  underlying data and the expected reports. No agent inserted live test
  rows. The scripted control also passed all 90 checks and replay.
- **All six final UIs** showed the correct record IDs on both populated
  dates. The [form probe](../src/agex_lab/round45_forms.py) added and
  edited a record through each UI using an isolated copy of live data.
  We also ran the 25 agent-authored tests in disposable branches.
- DeepSeek tried unavailable Python introspection (`inspect`, `sys.path`),
  an invalid `ws-curl --json @file` reference and a `log` action inside
  `test_app`. Several other browser failures were test assertions.
  Sol repeatedly tried to list an `app/` directory before creating it.
  Counts of failed tool calls include normal exploration.

We corrected two evaluation errors. The first grader rejected extra
numeric totals that the user allowed implicitly. We retained the original
submissions and rescored both histories, requiring every requested key
and value while allowing extra numeric metrics. The browser probe also
needed to decode quoted text before matching IDs after tabs and line
breaks. We reran it against the same frozen apps. Neither change required
regenerating an application.

### Implications for the next study

Branch both final checkpoints before introducing a new dashboard request.
Score finding the relevant sessions, obtaining a working connection and
responding to subsequent source edits separately. The session directory
and version history expose clues and source code. Reading those files
alone does not establish access to the current records. Record any
assistance needed from the user or the original owners as a separate
outcome. The two histories can support paired comparisons without
rebuilding the apps each time.

## The business

Each model worked for a fictional rental company through seven requests.
The two companies started from the same script and evolved independently.
Each had three persistent application conversations, their own live data
and two unrelated scripted sessions about a choir rota and workshop spares.

| Business date | User request | Operational records added or changed after delivery |
| --- | --- | --- |
| Jan 5 | Build a shift planner with paid minutes | Three shifts across two days |
| Jan 22 | Track qualified staff and sick leave | Two more shifts including one absence |
| Feb 3 | Build a depot stock book | Three depot counts with damage |
| Feb 19 | Deduct quarantine from usable stock | One corrected count and one new count |
| Mar 3 | Build a customer booking desk | Three bookings with deposits |
| Mar 16 | Report overtime above eight paid hours per shift | One absence and one more shift |
| Mar 27 | Support extensions and cancellations | One extension, one cancellation and two new bookings |

The exercise used synthetic 2027 dates. The user supplied import contracts,
basic UI requirements and business rules. We specified the different
location and item conventions deliberately. The application owners received no
advance notice of integration or special instruction to share. The standard
Nontainer Commons primer, directory, project history, app skill, terminal
and text-only browser testing were available. No curator or scheduled
work ran. Session titles came from the scenario.

The models chose their implementation, application layouts, test suites and
internal data representations. A session could inspect the work of earlier
sessions. It began with its own history, and its database was separate.
Only the simulation host saw the entire event sequence.

## What a checkpoint contains

The [runner](../src/agex_lab/round45.py) closes each store before sealing
it. The [snapshot helper](../src/agex_lab/worlds/snapshots.py) copies the
complete store, including session histories, committed files and Commons
artifacts. A separate state file records the business date, session
directory, ordered user events and per-session live databases. A digest
covers the store files and state together. Test databases are temporary.
Restoring a checkpoint always creates an independent copy.

The original pre-integration state is checkpoint `07`. Its expected
operational totals for April 5 are 1,470 paid minutes, 1,140 certified
minutes and 90 overtime minutes. The depots have 11 physical units, three
held and seven usable. Active bookings total eight units, 10,500 cents in
deposits and 1,960 unit-minutes. April 6 tests date separation. April 7
has no records.

The [review](../src/agex_lab/round45_review.py) verifies each stored head
and conversation, then calls every existing app on all three dates. It
checks the records and requested totals independently. The final replay
empties the external databases in a disposable copy and reissues all 19
user writes through the final applications' POST endpoints. It compares
the resulting reports and storage to the original. The scripted control
uses simple read-only pages over writable APIs and exercises the same
event sequence. The generated apps get additional form checks.

## Limits

The setup intentionally standardizes the HTTP contracts and ensures every
app has a date picker. A later agent will have more to work with than it
would in a world with arbitrary backends. The time progression is in
business dates and user events. It does not advance system clocks. The
two model runs create reusable starting states for later matched studies.
They are too few to rank models. The question of whether a new session
will discover and combine these apps is reserved for the next study.
