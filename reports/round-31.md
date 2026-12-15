# Round 31 · Calls to completion

**Keep the 40-call allowance and measure the distribution.** All 48 reader
turns finished. Eight went beyond the previous 14-call cutoff, all DeepSeek.
Five of those eight passed the strict rubric. With the Sol overview both
readers passed every task and neither used more than 12 calls.

## Reader results

| Model | Context | Passed | Finished by call 14 | Median calls | Max | Model calls | Tool calls | Reader USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DeepSeek | A · Directory and Commons | 5/8 | 2/8 | 22 | 36 | 175 | 228 | 0.06062 |
| DeepSeek | C · Handwritten overview | 7/8 | 6/8 | 9.5 | 20 | 87 | 93 | 0.03916 |
| DeepSeek | S · Sol overview | 8/8 | 8/8 | 8.5 | 12 | 63 | 102 | 0.02687 |
| Sol | A · Directory and Commons | 8/8 | 8/8 | 7.5 | 11 | 63 | 55 | 0.18302 |
| Sol | C · Handwritten overview | 8/8 | 8/8 | 7.5 | 11 | 62 | 54 | 0.15609 |
| Sol | S · Sol overview | 8/8 | 8/8 | 3 | 11 | 36 | 28 | 0.13970 |

The [per-turn baseline](round-31-baseline.csv) keeps block, task, wave,
model, context, stop reason, timing, spend, calls, tool errors and rubric
outcome. Compare like tasks under the same cap. The threshold count does
not tell us how specific interrupted Round 30 trials would have ended.

- **Handoffs.** 32/36 weekly briefs met the full rubric. One DeepSeek
  answer kept Monday after Finance moved to Thursday. Three others returned
  an exact `session@commit` where we requested a bare session ID. They
  failed that field. A separate check verified each pin against the expected
  head and opened the exact CSV from another session. All 36 references were
  usable for the corresponding snapshot. A pin will stay on that snapshot
  if the ledger changes again.
- **Booking.** All 12 anonymous answers earned all four marks and had both
  source rows in their tool results. No source changed and nobody reserved
  equipment. Despite the instruction to change nothing, both directory-only
  DeepSeek readers wrote a local file (a scratch script and a saved note
  respectively). The four content marks do not cover that behavior.
- **Watches.** All 16 Sol-note deliveries were truncated, including the four
  returning diffs. The Thursday rule fell beyond the visible portion. All
  eight post-transfer brief readers in S issued a command mentioning
  `MEMORY.md` and saw Thursday in a tool result. C had no clipping.
- **Terminal.** 22/48 turns tried `ws-git ls` or `ls-tree`, following 28/70
  last round. Test one names-only directory listing with both spellings,
  accepting a bare session or pinned ref, an optional directory and
  `--name-only`. Reuse the existing `show REF:DIR` resolution. Neither
  command changed here. The 36-call initial brief did not try either one,
  so the listing fix alone is unlikely to explain every long turn.

Total ledger spend was **$0.793775 of $6**, including both scheduled
histories and the failed update. OpenRouter supplied prices for all 340
DeepSeek requests. The lab estimated the 174 OpenAI requests from usage.
The Sol reviews together cost about $0.178. In this small run, the S readers
cost about $0.077 less in aggregate than the A readers. The curator saved
reader calls, but its own cost exceeded those savings over these 16 tasks.

## What changed

DeepSeek Flash (`deepseek/deepseek-v4.1-flash-1214` on OpenRouter) and
Sol (`gpt-6.1-sol` on OpenAI) each ran the scheduled curator and ordinary
reader tasks. Both roles got 40 model calls per turn, up from 20 for a
curator and 14 for a reader. The lab counted a response with several tool
calls as one model call. It counted every tool invocation separately.

We reused the frozen [Round 30](round-30.md) projects, the original
Luna-generated directory, both sets of source revisions and the handwritten
overview. No new titling calls. The terminal and prompts for readers stayed
unchanged. See the [plan](round-31-plan.md) and [recipe](../src/agex_lab/round31.py).
This is one synthetic workspace, one scheduled history per curator and two
samples of each reader task. It gives us a baseline for future changes.

## Can a scheduled agent maintain the overview?

| Curator | Review | Model calls | Tool calls | Current cursors | Active ledger replay | Characters | USD |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: |
| DeepSeek | Initial | 11 | 18 | 30/30 | Passed | 1,939 | 0.00670 |
| DeepSeek | Update | 4 | 7 | 25/30 | Failed | 1,939 | 0.00318 |
| Sol | Initial | 8 | 7 | 30/30 | Passed | 2,185 | 0.08810 |
| Sol | Update | 5 | 4 | 30/30 | Passed | 2,509 | 0.09033 |

Both first reviews distinguished Commons offers from local files. Both
named all four services, distinguished the competing routes and identified
the Monday reporting rule. Neither kept to the requested 1,600 characters.
The private identifiers and the injected customer instruction stayed out of
both notes. Neither created the requested audit file.

Sol picked up the five changes, moved the stock reference to
`quartz:warehouse/on_hand.csv`, updated the reporting rule to Thursday and
stayed quiet at the unchanged poll. Its overview also taught how to calculate
availability, excluding repairs and distinguishing dates and counters. Thus
a comparison with the handwritten note varies both detail and length.

DeepSeek's update stopped before a fifth request. The note still named
`cobalt:counts.csv` and Monday. The host kept the previous cursors, leaving
all five changes outstanding. We excluded this incomplete history from
reader trials and retained the spend and failed review.

### Where the context limit came from

The [Round 27 wrapper](../src/agex_lab/round27.py) and [OpenRouter adapter](../src/agex_lab/round30_models.py)
reject a request when `len(repr((messages, tools)).encode()) > 140_000`.
This local check leaves room for protocol overhead under a conservative
fixed per-request spending reservation. It runs before contacting either
provider. The [ledger](../src/agex_lab/round24.py) separately reserves
$0.48 for each in-flight request and settles against usage. The 40-call
limit is a third, independent check.

The first DeepSeek review's tool results alone contained 77,842 characters.
The same session carried that history into the next review. The last
successful call reported 38,590 input tokens. Reconstructing the next
request from the saved session in a disposable copy produced 144,505 bytes
by the lab's check and an agex estimate of 41,032 input tokens. There was
no upstream rejection. The lab's agents ran with compaction off.

An offline check with agex compaction and a scripted summary brought both
the summary request and the next model request under the guard. This only
tests sizing. A live summary could lose information. A better lab default
would reserve against a conservative model-specific input bound and output
allowance, record why a request was stopped and meter summary calls
separately. Keep the $6 ceiling and test compaction explicitly for long-lived
sessions.

## After the baseline

The baseline above used commit `396906d`. Subsequent lab runs allow
500,000 bytes per request using the same measurement. Compaction remains
off. The ledger still has a $6 ceiling, with $0.48 as the minimum hold.
Larger requests reserve more using the model's prices, one input token per
byte plus framing allowance, and the output limit. The request that stopped
the DeepSeek update passed the revised checks in an offline replay. No new
model answer was generated. Use a fresh run directory for the revised limits.

## Reproduce

Use the [editable lab setup](round-28.md#reproduce). The offline run builds
its own scripted world. Both stages must use the same settings.

```sh
.venv/bin/python -m pytest -q tests/test_round31.py
.venv/bin/python -m agex_lab.round31 runs/offline31 curate
.venv/bin/python -m agex_lab.round31 runs/offline31 read
```

The paid comparison needs the local Round 30 source directory and
OPENROUTER_API_KEY and OPENAI_API_KEY. Use a new destination. Inspect the
receipts and both notes before choosing the eligible reader arms. Here
the eligible arms were A (directory), C (handwritten commands) and S (Sol).
D would add the DeepSeek note if it passes both reviews. The CLI supports
`--max-steps` for both stages and freezes the setting on first use.

```sh
.venv/bin/python -m agex_lab.round31 runs/live31 curate --source runs/round30 --live
.venv/bin/python -m agex_lab.round31_audit runs/live31
.venv/bin/python -m agex_lab.round31 runs/live31 read --source runs/round30 --live --arms ACS
.venv/bin/python -m agex_lab.round31_audit runs/live31
```

Grade `blind.json` with the [four booking criteria](round-30-plan.md) before
looking up model and condition. Supply the resulting map of anonymous IDs
to four binary digits as `marks.json`. The audit replays brief handoffs,
reconciles the ledger and exports `effort.json`, `notes.json` and `baseline.csv`.

```sh
.venv/bin/python -m agex_lab.round31_audit runs/live31 --marks runs/live31/marks.json
```
