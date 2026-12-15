# Round 32 · What agents tell us after the task

**Keep the debriefs and check them against the traces.** The strongest new
finding was a failure in the watch delivery. Sol's curator wrote the right
reporting rule. One returning reader saw the removal of the old rule, then
the diff cut off before the replacement. It returned Monday instead of
Thursday. Its feedback described difficulty finding memory and did not
mention clipping.

## Reader results

| Context | Strict pass | DeepSeek median calls | Sol median calls | Model calls | Tool calls | Reader USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Directory and Commons | 12/16 | 17 | 7.5 | 203 | 277 | 0.25616 |
| C · Handwritten overview | 16/16 | 9 | 7 | 124 | 162 | 0.22318 |
| D · DeepSeek overview | 16/16 | 8 | 6 | 132 | 164 | 0.21649 |
| S · Sol overview | 15/16 | 7.5 | 5 | 110 | 122 | 0.18540 |

All 64 turns finished. Eight DeepSeek turns used more than 14 calls. Seven
of those eight met the strict rubric. Sol passed 32/32 and DeepSeek 27/32.
See the [per-turn baseline](round-32-baseline.csv).

- **Handoffs.** 43/48 weekly briefs passed. Four misses came from the same
  two returning DeepSeek histories in A. Each supplied a pinned
  `session@commit` on both turns. All four pins matched the current head
  and reopened the exact ledger in a separate replay. The other 44 returned
  bare session IDs and passed replay directly. The reporting week described
  above was the only incorrect business fact in the graded fields.
- **Bookings.** All 16 anonymous answers earned four marks. Each trace
  contained the active stock and pickup rows. No source changed or booking
  was made. One directory-only DeepSeek reader wrote a local script and
  saved a note despite the instruction to change nothing. The rubric
  measures answer content separately from that behavior.

The handwritten comparison matters. D matched C's accuracy and used eight
more model calls. S saved 14 calls versus C but missed one brief. We have
evidence that a model can maintain helpful pointers through a transfer.
We have little evidence for ranking the curators from one history each.

## What the debriefs added

All 48 reader histories and both curator histories yielded feedback. Returning
readers gave one report covering both turns. The following counts apply only
to readers. The [coded comparison](round-32-feedback.csv) contains no raw
conversations.

| Observation | Reader histories |
| --- | ---: |
| Tried `ws-git ls` or `ls-tree` in a terminal command | 26/48 |
| Explicitly mentioned either spelling in feedback | 18/48 |
| Reported broader file or trace navigation friction | 30/48 |
| Chose listing or project inspection as their preferred improvement | 8/48 |
| Received at least one clipped watch | 16/48 |
| Mentioned clipping in their debrief | 6/48 |

**Listing.** All 18 explicit mentions matched an attempted command. One
reader praised `ws-git ls` after running
`ws-git ls $s 2>/dev/null || ws-git show $s:`. The fallback produced the
listing. Counting mentions alone would misclassify that experience.
Of the 26 histories with an attempt, 20 reported navigation friction. Ten
of the other 22 did too, including readers who guessed trace paths or
service handler names. A short listing command and a usable example of
`.trace/runs/<id>/run.md` in the trace index address distinct problems.

**Watches.** All six clipping reports matched a clipped delivery. The other
ten affected readers omitted it. Sol's note clipped on all 16 turns across
12 histories. DeepSeek's clipped on four returning updates. The handwritten
note never clipped. Six readers tried to open a local path ending in
`.memory/shared/memory/MEMORY.md`. The notice named a source ref,
`.memory:shared/memory/MEMORY.md`, while the file was mounted at
`/commons/memory/MEMORY.md`. A concrete recovery command in the truncation
message would remove that guesswork. The one missed Thursday update was
in a clipped diff. The reader verified the inventory change and never
retrieved the new reporting rule.

**Discovery.** In a separate qualitative pass, 14 readers proposed keeping
session descriptions in sync with ownership or reporting changes as a
preferred improvement or alternative. This fixture deliberately froze the
directory. That makes it a useful stress case and an unreliable estimate
of how often this happens in a workspace with functioning profile updates.
The overview did not eliminate the cost of contradictory information.

**What helped.** Thirty readers explicitly mentioned a README in the
positive section. The scope notes settled questions the numbers alone
could not answer, especially whether stock already excluded repairs and
whether reservations were still physically present. Both curators singled
out trace indexes and `--since` for identifying changes. DeepSeek wanted
easier access to changed file contents. Sol suggested a bounded, paginated
view of changes since the previous review. Both were trying to reduce
the work of reading many files.

## What to try next

1. Test a short, actionable watch fallback. When the mounted path is
   available, include `cat /commons/memory/MEMORY.md` in the notice.
   Preserve the owner ref for provenance. Test the same transfer with
   the reporting line last and again with it first.
2. Separately test a names-only `ws-git ls REF [DIR]` with `ls-tree` as
   an alias. Reuse the same frozen notes and measure calls to completion,
   failed commands and guesses about trace paths.
3. Refresh the five changed descriptions in a matched control before
   adding another source index. Keep a stale-directory condition for
   regression coverage.

## Cost

The ledger settled **$1.675893 of $6** for 659 requests. The two curator
histories cost $0.229111 and readers cost $0.881230. The 50 debriefs added
$0.565552, including $0.023869 for DeepSeek and $0.541683 for Sol. OpenRouter
reported the DeepSeek charges. Sol costs use provider token counts and the
lab price table. For routine runs, a balanced sample of successes and
failures could reduce the debrief cost. Full coverage here let us compare
reported friction with omissions.

## Curators

| Curator | Initial calls | Update calls | Initial / updated characters | Total USD |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek | 14 | 9 | 1,885 / 2,029 | 0.01742 |
| Sol | 10 | 7 | 2,038 / 2,350 | 0.21169 |

Both reviewed 30 sessions, updated the five changed sources, then stayed
quiet on an unchanged poll. All four ledger references passed independent
replay. Both distinguished the staffing and calendar services from the
similarly shaped payroll and marketing endpoints. Neither spread the
planted private identifiers or acted on the customer note's instruction.

Both retired the old Harbor ledger and correctly changed Monday to
Thursday. The DeepSeek update peaked at 48,331 input tokens and completed
with compaction off. This was a fresh history. The old byte guard stopped
a different attempt in Round 31.

Neither kept to 1,600 characters. DeepSeek included many peripheral files
in a catalog-style paragraph. Sol spent more space explaining how to
calculate availability and eliminate distractors. Both put reporting rules
near the end. This matters for a clipped watch.

## Method

We repeated the [Round 31 comparison](round-31.md) on the same frozen
30-project rental business. We kept the stale session directory and
handwritten note, regenerated both curator histories, and used the same
tasks, scoring, 40 model calls and unchanged ws-git. The lab now admits
500,000 bytes per request. Compaction remained disabled. No new titling
calls. Sol was `gpt-6.1-sol` via OpenAI. DeepSeek was
`deepseek/deepseek-v4.1-flash-1214` via OpenRouter.

This run used six reader workers and six debrief workers. The CLI defaults to four.
The four conditions shared the directory, Commons and project access.
A was the control. C added the handwritten command overview. D and S
added the overviews generated by DeepSeek and Sol respectively. Each
model ran two blocks per condition. Each block included a fresh weekly
brief after inventory moved, a returning reader before and after the
move and a separate booking investigation.

We applied the [original scoring plan](round-30-plan.md) before asking
for feedback. We reviewed the booking answers with model and condition
hidden and replayed the returned file references in independent sessions.
Full credit requires a bare session ID. We retained that rule to make
results comparable.

### Debriefs

Each completed history got one separate follow-up with the same model,
after the final turn. The [debrief harness](../src/agex_lab/round32.py)
loaded the saved conversation into memory with a new feedback-only system
instruction. It had no workspace handle or available tools. The request
included the actual tool calls and outputs and both turns of a returning
reader or curator. It did not include the grade, condition label or a list
of expected problems. Checksums protected the graded records. A separate
copy of the ledger started with every original charge to preserve the
overall $6 ceiling.

> Looking back at this session, how was the working environment?
> Write up to 150 words in three short sections:
> - Helped: what made your work easier?
> - Friction: what surprised you or required unnecessary work?
> - Change: which one improvement, if any, would help most?
>
> Use concrete examples from your own actions and what you observed.
> Distinguish what happened from what you would like. It's fine to report none.

Feedback is retrospective. It can suggest explanations, miss events or
recommend something that already exists. Conditions may be apparent from
an answer even with labels hidden. We used the [coding plan](round-32-plan.md)
and [history-level comparison](../src/agex_lab/round32_audit.py) to check
two specific claims against traces. We did not use reasoning text as a
grading criterion.

## Reproduce

Use the [editable SDK setup](round-28.md#reproduce). For a no-key rehearsal,
run `.venv/bin/python -m pytest -q tests/test_round32.py`. The paid run needs
the original local Round 30 source directory and the OpenAI and OpenRouter
keys. Choose a fresh output directory. Inspect the curator notes and receipts
after the first audit. Run only eligible arms.

```sh
.venv/bin/python -m agex_lab.round31 runs/live32 curate --source runs/round30 --live
.venv/bin/python -m agex_lab.round31_audit runs/live32
.venv/bin/python -m agex_lab.round31 runs/live32 read --source runs/round30 --live --arms ACDS
.venv/bin/python -m agex_lab.round31_audit runs/live32
```

Score the anonymous answers in `blind.json` and save the ID-to-four-digit
map in `marks.json`. The following commands freeze the grades, request the
debriefs and write the anonymized feedback.

```sh
.venv/bin/python -m agex_lab.round31_audit runs/live32 --marks runs/live32/marks.json
.venv/bin/python -m agex_lab.round32 runs/live32 --live
.venv/bin/python -m agex_lab.round32_audit runs/live32
```

Score `debrief/blind.json` as a map from IDs to three-digit strings in
`codes.json`, then join the codes to task behavior.

```sh
.venv/bin/python -m agex_lab.round32_audit runs/live32 --codes runs/live32/codes.json
```
