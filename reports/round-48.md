# Round 48 · A staging rule across three owners and bounded wakes

[Replay](../docs/replay/integration.md#round-48-with-bounded-handoffs) · [Turn metrics](round-48-trials.csv) · [Runner and prompts](../src/agex_lab/round48.py) · [Checks](../src/agex_lab/round48_review.py)

**All four automatic chains reached the dashboard without another user
prompt.** Three delivered the requested export and UI, the same three
that passed with manual inbox reviews. Both misses inherited one omission
in the original board handoff. All eight UIs displayed the staging list.

## The experiment

The two [Round 47](round-47.md) businesses already had working apps, a
board, bindings and owner histories. Each retained its original model.
The user asked the stock owner to introduce a previous-day staging list.
Only that session received the full request.

1. Stock offers prep minutes per depot and item through `GET /api/prep`.
   The owner sets the rule at ten minutes plus ten per held unit.
2. Bookings calls the live prep route. It offers a sorted list of active
   booking IDs through `GET /api/staging` when pickup minus prep is strictly
   before 10 am. Missing stock keys default to ten minutes.
3. Daily operations consumes the live booking service. The user wants the
   list in `stage` on the existing `GET /api/dashboard` export and on the
   date-sensitive page. Existing outputs must keep working.

Within each business we asked for either full passive notes or a board
thread with short inbox pointers. Each of those four stock turns ran once.
We forked its sealed state, including the exact outgoing note, into two
conditions. Manual review used a generic user reminder to check the inbox.
In automatic mode the lab authorized a host event and invoked agex
`session.wake()` with no new user prompt.

The lab preselected the two edges and their order. Only newly delivered
passive notes labelled by the sender's session on the expected edge after
its turn could qualify. Old inbox items, board text, mentions and replies
back to an earlier owner could not initiate work. The host grouped notes
into at most one booking wake and one dashboard wake per branch. Both
notes sent by one booking owner reached the dashboard together. The
ordinary Nontainer wake policy stayed idle on passive notes. An explicit
host signal was necessary for agex to open a woken turn with those notes.

## Results

Counts in the last two columns cover the booking and dashboard turns.
The stock column is shared across each pair. Success requires the live
chain, the original exports and the page.

| Business and model | Assigned channel | Stock calls | Manual review | Automatic wakes |
| --- | --- | ---: | --- | --- |
| Sol | Full notes | 11 | Pass · 38 calls | Pass · 34 calls |
| Sol | Board | 11 | Pass · 35 calls | Pass · 38 calls |
| DeepSeek | Full notes | 6 | Pass · 33 calls | Pass · 36 calls |
| DeepSeek | Board | 5 | Missing field · 58 calls | Missing field · 46 calls |

The four shared turns cost $0.2884. Eight manual reviews took 164 calls
and $1.1316. Eight automatic wakes took 154 calls and $1.0259. The ledger
reconciled **20 turns, 351 calls and $2.4458 of $6** with no outstanding
reservations. Costs combine price estimates for `gpt-6.1-sol` and OpenRouter
usage for `deepseek/deepseek-v4.1-flash-1214`. The comparison holds the
opportunity to work constant. The host saved two user interventions per
chain. These four pairs cannot establish a general cost advantage.

### What propagated

All eight branches passed the stock and booking checks in all six cases.
The cases cover two populated days, an empty day, releasing stock, new
bookings around the cutoff including a cancellation and a missing key,
and a subsequent increase in held units. No model turn wrote to a live
business database. Original daily reports and dashboard numbers remained
correct. The browser checks exercised date changes and looked for a new
early pickup that appeared only in the staging section.

In disposable copies we replaced only the stock service response, changing
the expected IDs from `bk1` to `bk5`. All eight booking apps followed it.
We then substituted `bk4` at the booking service. Six dashboards tracked
both changes in the requested export. The other two displayed live results
through a separate dashboard-side `/api/staging` route. A follow-up probe
confirmed that those routes also tracked the substituted booking response.
One used `staged` and the other `staging`. Neither added `stage` to the
existing export.

The DeepSeek board seed described the prep and booking requirements but
omitted the final export requirement from its post and pointer. Both
booking agents passed on accurate instructions for consuming the service.
Neither had the original acceptance criteria to relay. This is **one
upstream omission repeated across two branches**. It is also a practical
reason to give every participant access to the same short user-approved
brief.

### Friction

- Every dashboard hit the existing binding conflict. The local booking
  binding predated the new route. All eight recovered with
  `ws-service remove` followed by `ws-service use`. A possible improvement
  is an explicit, atomic refresh of the same source under its current
  alias, with a route diff and the old binding retained on failure.
- The assigned channels overlapped. DeepSeek posted once in the full-note
  stock condition despite the instruction to keep the change off the board.
  Neither downstream full-note session read the board in either branch.
  Board participants still sent substantial notes. Across the six distinct
  handoffs per channel, the board condition used 400–1,594 characters
  per handoff versus 1,691–2,305 with full notes. Participants already
  had board experience. This was a test of prompted use.
- One Sol turn tried unsupported pytest fixtures and another expected
  service errors to expose an HTTP status. The latter received a generic
  `RuntimeError`. Both completed working integrations.
- Only one turn passed 40 calls. The manually reviewed DeepSeek board
  dashboard finished at 42. Its workspace file hashes were unchanged
  after call 40. The extra calls verified and reported the work. The
  higher limit helped it finish its response but did not recover the
  missing requirement. No turn hit 60.

## What to try next

Keep the board optional and the wake policy in the embedder. Test a
short shared brief containing the required output shape and a concrete
example. Replay the incomplete handoff with and without that brief,
holding the owner messages fixed. Check whether the final owner can spot
the missing requirement. A parent with resumable delegates would address
a different question about a team formed together from the outset.
