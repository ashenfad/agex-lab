# Round 50 · The same brief in a direct note or a busy board

[Replay](../docs/replay/integration.md#round-50-with-a-busy-board) · [Turn metrics](round-50-trials.csv) · [Setup](../src/agex_lab/round50.py) · [Grading](../src/agex_lab/round50_summary.py)

**All eight dashboards passed.** A brief buried under 24 newer messages
worked as well here as the same text delivered directly. Every reader
saw the whole set of distractions in a single board read.

| Reader | Inbox calls | Board calls | First call showing the board brief |
| --- | ---: | ---: | ---: |
| Sol, manual | 13 | 17 | 2 |
| Sol, wake | 19 | 18 | 2 |
| DeepSeek, manual | 15 | 18 | 1 |
| DeepSeek, wake | 21 | 19 | 1 |
| **Total** | **68** | **72** | |

All eight returned the exact live list in six scenarios, preserved the
existing outputs and passed independent date-sensitive browser checks.
They followed both a substituted stock policy and a substituted booking
reply on disposable copies. Every reader refreshed the booking binding
and posted one closing reply. No live business records changed.

## What the reader received

The initial handoff in [Round 48](round-48.md) lost an exact requirement.
Every saved dashboard in [Round 49](round-49.md) showed the right staging
IDs, but only readers given a short acceptance brief put them in the
required `stage` field of `GET /api/dashboard`. There the brief was the
newest board post. Here we held its wording and author constant.

We restored the same two DeepSeek booking checkpoints from Round 48.
Both models inherited the dashboard owner's existing history and service
bindings. Within each pair the lab delivered the [same brief](../src/agex_lab/round49.py)
from the stock owner through one of two channels.

- **Inbox** added a passive note to the dashboard owner's existing inbox.
- **Board** added post 8 as a reply to post 6. The existing handoff still
  pointed to post 7. No note mentioned post 8.

Both boards then received 12 unrelated question-and-answer threads,
bringing them to 31 and 32 messages respectively. Both workflows still
asked readers to consult the board and post a closing update. A generic
user reminder started manual reviews. An existing host event started
automatic reviews. The extra inbox note never triggered a wake.

The lab checked the opening messages, history, parent revisions, board
writes and business data. Each trial used a disposable copy, with curation
off, editable Nontainer `dfc6b13`, a 60-call limit and a 500,000-byte
context guard. The models were GPT-6.1 Sol and DeepSeek V4.1 Flash 1214.

## What the comparison tells us

Both DeepSeek board turns received the full brief in a tool result on
call one. Both Sol turns received it on call two. The agents used Python
to read the bound board service. Some printed every message and others
printed a range starting near the old handoff. All four board readers
received every unrelated post along with the brief. Even the readers who
already had the brief in their inbox were asked to check the board.

That makes this a test of using the right detail among distractions.
The board had no pagination, the discussion fit in the tool result and
the messages were unrelated. A later correction to the same requirement
or a thread beyond the first page would pose a different problem. We
also supplied the brief ourselves. These results say little about how
often an owner would write one spontaneously.

For a direct request, include the exact acceptance detail in the note.
For a change involving several owners, keep a shared copy that anyone
joining later can inspect. A headless Commons app can serve that role.
The extra value to measure is whether a later reader can recover a
decision without tracking down whoever made it.

## Friction and cost

- Direct delivery took fewer calls in both manual pairs and more in
  both wake pairs. Counts include implementation and testing. Sol's
  manual board turn used four more calls and four more file edits than
  its inbox turn. This sample gives little evidence of a speed advantage.
- Twice DeepSeek probed `/api/prep` on its existing stock binding and got
  `LookupError: unknown service or route`. Its dashboard only needed the
  booking service. Once it tried to bind bookings again and followed
  the command's suggestion to use `ws-service refresh bookings`.
- Sol's wake inbox turn imported fixtures from `tests.test_dashboard`
  in `tests/test_staging.py`. During collection the imported module's
  `from host import call` failed, even though its own tests passed.
  Sol moved the cases into the original file. All 15 Python and five
  JavaScript tests then passed. This is a candidate for a small
  `ws-pytest` reproduction. The trace alone doesn't establish the cause.

The eight completed turns used 140 calls and an estimated $1.4106.
OpenAI rate-limited the first Sol board wake attempt after 15 calls
($0.2050). Its saved dashboard passed a separate offline audit before
the agent had posted a closing reply. We archived it and restarted the
wake pair from the original checkpoint with paced requests. The grader
verified identical input on retry.

Total estimated spend was **$1.6156 of $6**. Even counting the full
$2.4968 reservation for the rejected request, the ledger ended at
$4.1125. The reservation is a precaution, separate from estimated spend.
Sol's board turns had a much higher share of cached input tokens, so
the observed cost difference is a poor guide to channel choice.
