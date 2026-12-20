# Round 47 · A headless discussion board for independently owned apps

[Replay](../docs/replay/integration.md#round-47-with-a-headless-commons-board) · [Turn metrics](round-47-trials.csv) · [Board fixture](../experiments/round47/) · [Prompts](../src/agex_lab/round47.py) · [Offline checks](../src/agex_lab/round47_review.py)

**A session-built Commons app worked as a shared discussion board.** All four
board dashboards and three of four notes-only dashboards passed every live
check. The board added work in every pairing. The clearest benefit was a
readable record of requests, progress and outcomes. This scenario gave
owners little reason to negotiate with one another.

## Matched comparison

Each cell shows live checks passed out of six, model calls across all
sessions and cost in USD. Each row uses two independent copies of the
same [Round 45 business](round-45.md) and original owner conversations.

| App builders | Dashboard | Passive notes | Notes and board |
| --- | --- | --- | --- |
| Sol | Sol | 6/6 · 58 · $0.570 | 6/6 · 71 · $0.651 |
| DeepSeek | Sol | 6/6 · 56 · $0.239 | 6/6 · 78 · $0.349 |
| Sol | DeepSeek | 0/6 · 46 · $0.309 | 6/6 · 90 · $0.369 |
| DeepSeek | DeepSeek | 6/6 · 90 · $0.065 | 6/6 · 121 · $0.078 |
| **Total** | | **18/24 · 250 · $1.182** | **24/24 · 360 · $1.448** |

The board condition used 44% more model calls and cost about 22% more.
Even across the three pairs that succeeded both ways, the board took
270 calls against 204. Requiring both channels contributes to this cost.
Sol built the service once in another 10 calls for $0.0526. The shared
ledger reconciled **620 calls and $2.6823 of $6**, including the build,
using Sol price estimates and OpenRouter usage. No outstanding reservations.
Models were `gpt-6.1-sol` and `deepseek/deepseek-v4.1-flash-1214`.

These are four matched cases with two underlying businesses, one sample
per condition. The only differing outcome involved a truncated response.
The result gives little evidence about a causal improvement in success.

## What differed

The [Round 46 task](round-46.md) and owner order stayed fixed. Both arms
explicitly asked participants to coordinate using passive `ws-sessions send`
notes, avoid polling and keep business records out of messages. The board
condition also supplied the board and asked participants to read and post
there. The study tests a taught collaboration convention. It cannot tell
us whether agents would discover or adopt the board spontaneously.

In each copy a fresh dashboard session contacted all three relevant
owners. A targeted note qualified the receiving session for one user
review turn. The lab then gave the dashboard one follow-up. Posts never
caused a wake. There was no curator, delegation or shared writable tree.
The three owners remained independent peers with their original app data.

The [Sol build](../src/agex_lab/round47_board.py) ran separately. We copied
its files and conversation into both businesses and started each trial
with an empty board. The service exposes GET and POST on `/api/posts`,
stores one row per post in its own database and checks optional parent
IDs. Two scratch sessions verified posting, reading, reply validation,
test isolation and no inbox delivery. IDs use the previous maximum plus
one, safe only for this sequential study. Authors are self-reported.
Neither mentions nor author strings should confer authority.

## What people could see on the board

All 20 board turns posted. There were 23 posts, including 13 linked
replies. Every reply referenced a post by the dashboard. Ten came
from owners, three from the dashboard updating its own thread. Nobody
replied directly to another owner's post. Owners could see peer updates
and sometimes used similar wording, but they could also inspect each
other's Commons documentation. We cannot attribute agreement to the board.

Both Sol dashboards on the board published a proposed integration
contract in Commons and revised it after owners explained their actual
schemas. Neither notes-only Sol dashboard published one. In the
DeepSeek-built business, Sol also offered the completed dashboard as
`depot-dashboard`. A fresh session bound only that service and passed
all six probes, reaching the three live databases through the dashboard
without writing any of them.

The four participating sessions in each board copy retained 16 board
bindings in total. Removing them on scratch copies preserved all 24 live
checks and the source reports. A binding is evidence of a relationship.
A dependency view should be cautious about treating every binding as
required to run the app.

## Correctness and friction

- No first turn produced a live dashboard. Six initial exports reported
  unavailable sources with 502 or 503. One endpoint was missing. One
  returned HTTP 200 with zeros and empty lists despite unavailable sources.
  Its UI mentioned the missing data, but an export consumer could mistake
  the result for an empty day.
- All 24 owner turns replied and offered GET-only routes. There were zero
  writes to the three live business databases. Replaying the original
  imports reproduced both storage and reports in all eight final copies.
- The six probes cover the initial, second and empty days, then a sick
  worker, released stock and changed bookings. They require correct values,
  reads of all three live sources and no writes. The seven working
  dashboards rendered the expected totals and flagged IDs on date change
  and after edits. Their 90 authored Python tests passed, plus five JS
  tests on the DeepSeek board dashboard.
- In the all-DeepSeek board trial the stock owner changed an undated
  `GET /api/stock` from HTTP 400 to all four records and updated its test.
  It had just read the staffing offer, which allowed undated reads.
  A similar change happened in Round 46 without a board. The booking
  owner changed record order from storage order to date, pickup and ID.
  Daily correctness alone misses these contract changes.
- Tool errors totaled 51 with the board and 24 with notes. These include
  failed searches and diagnostics. Agents tried locating built-in commands
  under `/usr/bin`, inspected unavailable Python modules and tried binding
  their own contributions. A provider can check a manifest locally.
  A different session is the place to exercise its binding.

## Limits and next test

Three of four initial DeepSeek dashboard turns hit the 40-call limit,
including both board turns. All had sent all three notes. The original
failed turns counted in full. We verified the saved histories, inboxes,
peer heads and board writes before allowing normal owner reviews.
There were no replacement turns. All three eventually passed 6/6.
One tried sleeping and polling while waiting for owners that could
only act after it yielded. Another was still changing the UI at cutoff.

The remaining DeepSeek dashboard, with notes on Sol apps, bound services
on follow-up but stopped at the 6,144-token output ceiling on call four.
It saved no dashboard. Raising a call limit cannot solve that failure.
For a separate diagnostic, record progress at call 40 and allow up to
60, distinguishing productive edits from checking for unavailable replies.

Keep the board optional. Test a task where one owner changes a convention
that another owner must accommodate. Compare short inbox pointers to a
shared thread against full private notes, holding turn opportunities
constant. Score correct propagation, avoidable changes, calls and cost.
A parent with pinned, resumable delegates is a separate experiment in
long-lived teamwork. The rental owners each predate this integration.
