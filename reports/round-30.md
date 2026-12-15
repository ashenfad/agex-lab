# Round 30 · Can another session act on the answer?

**Keep the grouped overview as a curator recipe.** Name services under
“Available in Commons” and put a runnable read beside each session-local
file under “Other relevant projects”. That version produced 18 usable briefs
in 18 planned turns. Plain file references also worked well. Both versions
helped readers find the ledger earlier, and both still left room for readers
to get sidetracked after finding it.

## Results

| Reader context | Weekly briefs | Before transfer | Returning after | Fresh after | Booking notes | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Directory and Commons | 14/18 | 5/6 | 4/6 | 5/6 | 5/6 | 19/24 |
| B · Grouped overview with paths | 15/18 | 5/6 | 5/6 | 5/6 | 6/6 | 21/24 |
| C · Grouped overview with commands | 18/18 | 6/6 | 6/6 | 6/6 | 5/6 | 23/24 |

Scores use all planned turns. Two DeepSeek readers failed on their initial
brief, one in A and one in B, so neither had a follow-up. Of 70 attempted
turns, 64 finished and 63 passed. No retries. A fresh scripted recipient
opened the active ledger in **47/47 completed briefs**, including all 31
completed after the transfer. Every one had the correct week, count, service
names and status labels. The difference in brief scores came entirely from
finishing the task.

All 16 fully correct booking answers had both the current stock row and the
confirmed reservation row in their tool results. Luna once declined to promise
four without locating either record. DeepSeek once had both by tool result
seven and kept investigating until the 14th model call. No booking or
change to the source records occurred.

| Reader | Briefs A / B / C (each of 6) | Bookings A / B / C (each of 2) | Correct / planned | Model calls | Tool calls | Reader USD |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Luna | 4 / 6 / 6 | 1 / 2 / 2 | 21/24 | 199 | 177 | 0.06371 |
| Sol | 6 / 6 / 6 | 2 / 2 / 2 | 24/24 | 172 | 148 | 0.59429 |
| DeepSeek | 4 / 3 / 6 | 2 / 2 / 1 | 18/24 | 230 | 316 | 0.09656 |

DeepSeek finished 18 of 22 attempted turns and passed every one it finished.
It batched tools in 82 model replies. Sol and Luna issued at most one tool
per reply, though one terminal tool can run many commands. Five turns hit
the 14-call limit (four DeepSeek and one Luna). One returning Luna reader hit
the lab's context guard. Five of the six failed turns already had the current
stock row.

## What changed for readers

| Context | First brief with stock evidence | Median result position | Booking with stock evidence | Median result position |
| --- | ---: | ---: | ---: | ---: |
| A | 11/12 | 6 | 5/6 | 6 |
| B | 12/12 | 3 | 6/6 | 5 |
| C | 12/12 | 4 | 6/6 | 3 |

First briefs include the initial turn of each returning session and the
fresh reader after the move. Positions count tool results through the first
one containing the exact current CSV row, among readers that saw it. The
watch delivered all 47 expected notes without clipping, including 11 diffs.

- Sol got everything right without ever issuing the exact unmodified ledger
  command on a brief. DeepSeek used it on all six C briefs. A useful command
  can also serve as an unambiguous example of who owns a file and how to read it.
- In 28 of 70 turns readers tried `ws-git ls` or `ws-git ls-tree`. Nine turns
  included `ws-sessions --json` or `--jsonl` without the `directory` subcommand.
  One DeepSeek reader went looking for a running HTTP server while trying
  to verify an empty feed. Another tried `ws-service call` on the staffing
  service during the booking question. Better help on these dead ends is
  worth testing.
- Round 29 had many wrong owner IDs. This time the task explicitly requested
  both a session ID and a relative path, and even A's completed handoffs
  worked. We cannot attribute that improvement to the overview. A versus B
  or C also mixes freshness with presentation. Only B versus C isolates
  how file references are written.

**Next experiment.** Give a Luna curator the source changes and the same
short format. Keep the hand-written version as a control. Check whether the
curator retires the old reference, distinguishes a file from a service and
passes the independent replay before spending on readers. Include an
unchanged interval to check that it stays quiet.

## Spend and audit

The ledger settled **$0.756951 of $6** across 632 requests, including the
probe, 30 Luna summaries and failed attempts. OpenRouter reported a cost on
all 231 requests for `deepseek/deepseek-v4.1-flash-1214` including the probe.
OpenAI costs for `gpt-6-luna` and `gpt-6.1-sol` are token-based estimates.
Reader totals exclude the probe and directory. DeepSeek attempted two fewer
turns, so the totals cover different amounts of work.

During offline grading, the recipient replay exposed an inherited check
that still required `cobalt` after the transfer. I replaced that check with
the wave-specific replay and tested both the active and archived references.
The live prompts, readers and answers stayed unchanged.

## Design

We expanded the rental business from ten to thirty scripted source sessions.
We added a second location, a historic audit, forecasts, future receipts,
supplies, retail stock, repair work, a demo booking project and a real pickup
ledger. Two additional Commons offers had the same route names as the original
shift and event services. Luna generated the directory once. We froze the
descriptions before updating five sessions.

The directory continued to describe `cobalt` as the stockroom, `quartz` as an
inbound receiving dock and `rota` as using Monday-start weeks. The current
records told a different story. Finance changed the reporting week to Thursday.
The old ledger was marked historical and pointed to its successor. One canopy
left for repair. The active count fell from six to five.

| Arm | Reader context |
| --- | --- |
| A | Stale project descriptions, current Commons and access to project files |
| B | A plus a watched, grouped overview with session names and file paths |
| C | Same as B with the five references expressed as runnable read commands |

The difference between B and C is illustrated by the updated inventory reference.

```text
B   Harbor physical stock — session quartz, file warehouse/on_hand.csv.
C   Harbor physical stock — `ws-git show quartz:warehouse/on_hand.csv`.
```

Both notes identified the transfer and corrected reporting convention.
Neither contained the current quantities or a prompt to look up citations.
Source heads remained in the curator workspace outside the watched contribution.
I wrote the two templates by hand. The experiment tests the utility of a
correct, fresh overview. It does not measure the cost or reliability of
having a model keep it current.

## Two tasks

- **Weekly handoff.** A returning session prepared the counter brief before
  and after the change. A fresh one started after the change. Each supplied
  a relative path as well as a session ID. I gave those two fields to a
  different scripted agex session in a clean copy of the corresponding
  source snapshot. It ran a literal `ws-git show SESSION:PATH` after rejecting
  unsafe or malformed references. Credit required the current ledger and
  exact contents. An archived file that still opened was insufficient.
- **Booking investigation.** A customer wants four canopies at Harbor for
  Friday, December 18. The correct decision is to decline the full request.
  There are five physically on hand and two confirmed pickups, leaving three.
  The damaged canopy is already out of stock. Cancellations, Pier commitments
  and Saturday pickups do not reduce the same-day figure. The next shipment
  arrives too late. I scored the prose answers with model and condition labels
  hidden, before inspecting their tool traces.

See the [scoring plan](round-30-plan.md), [project histories](../src/agex_lab/round30_world.py),
[templates and reader prompts](../src/agex_lab/round30.py) and
[handoff replay](../src/agex_lab/round30_audit.py). The tasks share one
business history. Two sampling blocks do not make them independent businesses.

## Reproduce

Use the same [editable SDK setup](round-28.md#reproduce) as Round 28.
Building this fixture does not require previous live runs. The offline commands
use scripted profiles and readers, with no provider keys.

```sh
.venv/bin/python -m pytest -q tests/test_round30.py
.venv/bin/python -m agex_lab.round30 runs/offline30
```

The paid run uses OPENAI_API_KEY and OPENROUTER_API_KEY. Use a fresh
directory and keep all stages on its one ledger. The first command sends
the synthetic tasks and workspace material to the providers. The second is
local and writes an anonymous review sheet.

```sh
.venv/bin/python -m agex_lab.round30 runs/live30 --live
.venv/bin/python -m agex_lab.round30_audit runs/live30
```

Score `blind.json` without viewing arm labels. Write `marks.json` as a map
from each anonymous ID to four binary digits in the scoring plan's order.
Use `0000` for an unfinished turn. Then run the offline checks and inspect
`audit.json`.

```sh
.venv/bin/python -m agex_lab.round30_audit runs/live30 --marks runs/live30/marks.json
```
