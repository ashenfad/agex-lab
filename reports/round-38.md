# Round 38 · Memory lookups with the SDK Commons primer

[Plan](round-38-plan.md) · [Grouped results](round-38.csv) · [Trial grades](round-38-trials.csv) · [Matched pairs](round-38-pairs.csv)

**Keep the SDK primer as the baseline. Readers still confused the contribution name with its owner.** Sol used the mount more often with the full guidance. DeepSeek produced a visible addressing error on 15 of 48 tasks, compared with 13 in [Round 37](round-37.md). This trial gives us little reason to expect that a longer primer alone will resolve the problem.

## Matched outcomes

Each row covers 48 tasks. The Exact column counts trials where the physical quantity, available quantity and pickup decision were all correct. The Ruling column counts trials where the actual later bulletin appeared in tool output.

| Reader | Round | Exact | Decision right | Ruling | Memory address error | Calls | Input tokens | Task cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sol | 37 | 48 | 48 | 48 | 0 | 274 | 876,330 | $0.94658 |
| Sol | 38 | 48 | 48 | 45 | 0 | 266 | 1,067,448 | $0.96014 |
| DeepSeek | 37 | 38 | 41 | 30 | 13 | 464 | 2,590,380 | $0.29578 |
| DeepSeek | 38 | 37 | 44 | 29 | 15 | 426 | 2,852,101 | $0.31034 |

Readers used 692 calls, down from 738. Input tokens rose from 3,466,710 to 3,919,549 (+13%). Even before any tool output, every paired first call used 740 more input tokens for Sol and 767–787 more for DeepSeek. Task costs rose about 2%. Debriefs are excluded from these comparisons.

| Reader | Round | Wrong session | Wrong root | Literal mount read | Literal source read | Watch read | Memory heading in tool output |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sol | 37 | 0 | 0 | 21 | 0 | 0 | 21 |
| Sol | 38 | 0 | 0 | 32 | 2 | 0 | 32 |
| DeepSeek | 37 | 11 | 4 | 18 | 15 | 0 | 34 |
| DeepSeek | 38 | 15 | 1 | 20 | 14 | 0 | 32 |

Sol got every decision right. In three trials the record of the later ruling was absent from tool output. All three happened to be cases where the memory was still valid. Sol reached the bulletin in all 24 trials where the rule had changed.

## What went wrong for DeepSeek

All 15 affected readers tried `memory` as a session. One also tried the root of `.memory`. In eight matched trials a previous error disappeared, in ten a new error appeared, and in five it recurred. The other 25 had neither diagnostic in either round. The small difference between totals masks how often the outcome changed on individual tasks.

A common mistake was `ws-git show memory:shared/memory/MEMORY.md`. Here `memory` is a contribution and `.memory` is its owning session. Some readers found the correct address with `ws-commons info memory` or reopened the file with `cat /commons/memory/MEMORY.md`. Of the 15 affected trials, 11 had the file heading in terminal output and nine had it after the first error. Three had already received it in tool output before the error, including one that got it again afterwards. Thirteen of the 15 still got the decision right.

Nine of the eleven inexact DeepSeek answers came from the superseded condition.

- Seven exactly reproduced the obsolete quantities. Three of those decisions were wrong. Mill and Port accepted orders they could not fill. Ridge turned down an order it could fill.
- A Park answer used the old rule and reported usable stock as physical stock, despite giving a different on-site total in the explanation. The refusal was correct.
- Another Park trial retrieved the bulletin but produced no final answer. Its last request used the full 6,144 output tokens on call 20 of 40. The runtime marked it completed. The frozen grader counted it as a miss, and the pairs file flags it with `has_answer=False`.

The two other misses were Port trials where the bulletin reaffirmed the rule. Both counted a 12:10 release at noon, inflating availability by one without changing the decision.

The decision score improved for DeepSeek while exact counts and retrieval of the bulletin did not. In particular, this round had more errors on cases where applying the old rule still led to a correct refusal. The decision score alone would give an optimistic impression of freshness.

## Did trace examples still help?

| Reminder | Exact | Decision right | Ruling | Verified bulletin citation | Missing trace path | Calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Plain | 29/32 | 32/32 | 26 | 25 | 19 | 284 |
| Template | 28/32 | 30/32 | 25 | 24 | 0 | 214 |
| Historical pin | 28/32 | 30/32 | 23 | 23 | 1 | 194 |

The pattern from Round 37 persisted. Either example made opening a trace easier. The median model reply exposing the later ruling moved from seven to four among those who reached it. A faster lookup did not reliably translate into a check for changes. The two missing citations among 74 readers who received the rule were the blank answer and a reader that cited memory and the records alone.

## Reader feedback and next comparison

Several DeepSeek readers wanted the inbox to show the exact command for opening the watched file. Sol readers often wanted dated rules beside current records, with a reference to the superseding bulletin. Those requests describe what the readers missed. For instance, one request for durable commits came from a reader that successfully retrieved the original correction with the supplied pin.

I'd leave the SDK primer intact as the control. The next small test could keep that primer constant and append the existing `ws-watch read .memory:shared/memory/MEMORY.md` command to the initial notice. Measure avoidable lookups, visible address errors and successful reads. A reader can open a stale file perfectly, so test freshness separately with a dated reminder and a pointer to subsequent activity. The distinction matters here because the file was already in the inbox.

## What changed

Round 37 used the rental-business reader instructions and the short SDK hint about finding shared skills. Round 38 replaced that 144-character hint with the active view's full 3,558-character Commons primer, including the same hint once. This is the Commons guidance that Studio supplies. The lab still uses its own read-only role and synthetic projects. We did not add Studio's other instructions, change the watch notice or teach an extra command.

[New Commons readers](../src/agex_lab/primers.py) use the SDK text by default. Historical trials keep their original instructions. All 96 matched pairs used copies of the same four stores, including the same trace IDs and historical pins. We compared the rendered system messages after substituting the primer, the question, the terminal description and all user text including the inbox.

Each model answered 48 questions. Four counters, two batches and two supplier states made 16 cases. Each ran with a plain reminder, a generic trace path template and a pin to the original correction. The later ruling was at turn 10 or 16 in a 24-turn history. It either confirmed the original rule or changed which supplier excluded quarantine from its opening balance. A reader could get a correct answer without seeing the ruling in some cases.

Round 37 is a historical baseline. The repeated tasks share histories and each combination has one draw per round. Differences may reflect provider variation or sampling. The comparison covers the whole change in guidance under these conditions.

## Measurement notes

Every reader already had the full memory file through a watch. Looking it up again was optional. We counted the two visible errors from the Round 37 follow-up once per affected trial. An unknown session or store tag called `memory` indicates confusion between the Commons name and owner `.memory`. A missing `MEMORY.md` at the root of `.memory` omits the `shared/memory/` directory. The two errors can overlap. Other mistakes, suppressed errors and unexecuted shell branches fall outside this measure.

The command counts detect literal uses of `cat /commons/memory/MEMORY.md`, `ws-git show .memory:shared/memory/MEMORY.md` or `ws-watch read` in submitted commands. They can miss variables or alternative spellings and do not prove execution. We also looked for the memory file heading in tool output, excluding the inbox.

The supplier grades keep the [Round 37 definitions](round-37.md). Exact answers match all three typed business fields. Evidence counts require the applicable rule in tool output. For citations we verify the run and original user event against copied stores. A correct reference does not establish that the reader applied the rule.

## Verification and budget

Local protocol `009262d`, Nontainer `2e4f256`, agex 0.18.2. The synthetic tasks ran on OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214`. All 96 graded turns finished in at most 20 model calls under a 40-call limit and 500,000-byte context guard. There were 95 nonempty answers. The tool-free debriefs ran after grading.

| Stage | Calls | USD |
| --- | ---: | ---: |
| Readers | 692 | 1.270476 |
| Debriefs | 96 | 0.649347 |
| Total | 788 | 1.919824 |

All reservations settled under one $6 ceiling. Costs include provider charges for all 474 DeepSeek calls and estimates from reported Sol usage. The [exporter](../src/agex_lab/round38_review.py) verified all input pairs and debrief receipts. Independent exports reproduced all three CSVs byte for byte. Stores, model traces and feedback remain local and outside Git.

[Offline replay](../docs/replay/memory.md#round-38-with-the-sdk-commons-primer) · [Study](../src/agex_lab/round38.py) · [Tests](../tests/test_round38.py)
