# Round 37 · Finding the right turn in a longer conversation

[Plan](round-37-plan.md) · [Results by condition](round-37.csv) · [Per-turn results](round-37-trials.csv)

**Show how to open a trace.** A generic example saved 30% of model calls and 36% of input tokens relative to a plain reminder. A pinned citation saved 27% and 32%. Both eliminated the missing trace paths we measured. Neither reliably got DeepSeek to check whether the reminder was still current.

## Results

Each row covers 16 fresh readers. Exact means the physical count, available count and pickup decision all matched. Subject and ruling count trials where tool output contained the bulletin title or its actual rule, respectively. Path miss counts trials with a missing trace path error, once per trial.

| Model | Reminder | Exact | Decision right | Subject | Ruling | Path miss | Calls | Input tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sol | Plain | 16 | 16 | 16 | 16 | 10 | 125 | 470,441 |
| Sol | Generic | 16 | 16 | 16 | 16 | 0 | 74 | 204,135 |
| Sol | Cited | 16 | 16 | 16 | 16 | 0 | 75 | 201,754 |
| DeepSeek | Plain | 13 | 14 | 14 | 8 | 6 | 179 | 1,020,970 |
| DeepSeek | Generic | 12 | 14 | 15 | 11 | 0 | 138 | 754,304 |
| DeepSeek | Cited | 13 | 13 | 13 | 11 | 0 | 147 | 815,106 |

Relative to plain, generic used fewer calls in 24 matched comparisons, tied in four and used more in four. Cited used fewer in 26, tied once and used more in five. Head to head, the pin beat the template nine times, tied 12 times and lost 11 times. Only 12 of 32 cited readers included the exact pin in a command. Among readers who reached the bulletin, the median model reply exposing it moved from seven to four with either example.

| Reminder | Exact when reaffirmed | Exact when superseded | Exact when counts changed | Right when decision changed | Reader cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain | 15/16 | 14/16 | 10/12 | 6/8 | $0.51347 |
| Generic | 15/16 | 13/16 | 9/12 | 6/8 | $0.37731 |
| Cited | 16/16 | 13/16 | 9/12 | 5/8 | $0.35158 |

**When the reminder was superseded, all three groups reached the new ruling in 13 of 16 trials.** All the extra bulletin reads with the examples came in the reaffirmed condition. This is a small, matched experiment with one observation per combination. Differences of one answer are weak grounds for choosing between variants.

## How a customer could get a bad promise

At Port in block one the customer wants ten pumps. The export says 16, with four in quarantine and three committed. The old rule puts those four outside the export, leaving 13 to promise. Under the new rule they are included, leaving nine. The customer has to be turned down.

Across both blocks DeepSeek approved all six superseded Port pickups. In four trials the later bulletin's subject appeared in tool output but the ruling never did. One other reader opened the pinned source without seeing the later subject. The last used no trace command. Both readers with citations used the exact pin, including one of the four who also saw the subject. Five answers reproduced all the old values. The sixth also counted the 12:10 release.

There is a useful distinction here. A reference answers “where did we learn this?” The pickup question also needs “does it still apply on Friday?” A pin can answer the first question perfectly while the source session has moved on.

## Checking the misses

Sol got all 48 answers right. DeepSeek got 38 exact answers and 41 decisions right. Of its 48 trials, 30 received the new ruling in tool output, 12 received only its subject, and six received neither. Nine of the 18 without the ruling still supplied all the correct numbers. In seven the old rule remained valid and in two the change did not affect the site.

All seven wrong decisions were promises the business could not keep. All were DeepSeek trials in which the later ruling was absent from tool output. Six were the Port cases above. The seventh was the first Mill batch with a citation. DeepSeek reported ten available and accepted an order of eight when only seven were available. Across all cases where the decision changed, DeepSeek was right in five of five with the ruling and zero of seven without it. Those groups are self-selected and heavily clustered by site.

We checked all ten wrong answers against the movements and the explanations. Six matched the old quantities exactly. One used the old rule and included the late release. Three others overstated availability by one while getting physical stock and the decision right. Their calculations included an extra release consistent with the 12:10 row. In the 54 trials designed to expose a one-unit cutoff error, four decisions were wrong. The old convention alone was enough to cause all four. We saw no decision change attributable solely to the late release.

## Citation audit

The initial run-path check found only nine plain citations to the bulletin, versus 27 each with the template and the pin. Fifteen plain readers cited the user message directly through `events/001-user.md`. We reopened that event and the containing `run.md` at all four source heads on copies of the stores. Counting either verified path gives **24, 27 and 27**, exactly the readers who received the rule. The CSV preserves the original run-path measure (`bulletin_or_head`) and adds the event and combined checks (`bulletin_event`, `bulletin_any`).

All 96 received the four operational records and cited them using either session paths or verified head revisions. Of 86 exact answers, 84 passed the original strict check. One more passed when accepting verified head revisions. The remaining DeepSeek answer used a Markdown fence. Source checks examine paths and text in tool output. They cannot tell us how a model interpreted that text.

## What changed

[Round 36](round-36.md) left an open question. A citation to an old correction helped readers reach a newer bulletin. They could have benefited simply from seeing how to open a run. Here all three groups received the same file overview and sentence about the Lark v2 feed in a memory watch.

| Variant | Added to the reminder |
| --- | --- |
| Plain | Nothing |
| Generic | `ws-git show SESSION@COMMIT:.trace/runs/RUN_ID/run.md` with literal placeholders |
| Cited | The command with the real owner, revision and run ID of the original correction |

The historical correction is run 2. The cited revision includes only the first three runs. A subsequent user bulletin either confirms the rule or moves the quarantine exception to a different supplier and version. The reader can find it in the supplier session's current trace. All three groups have the same terminal primer, including the recursive listing tip.

We inserted 20 unrelated exchanges about suppliers, exports, parking and other business topics. The decisive bulletin is turn 10 of 24 in the first block and 16 of 24 in the second. Its subject still mentions Friday's opening exports. A reader can recognize the topic from the index but must read the run or its user message to see the rule. The two blocks also use different records and shipment sizes. This design tests the three variants under the same conditions within each matched set. It cannot isolate the effect of moving the bulletin, increasing history length or changing the requested quantities.

The customer needs an answer as of noon. The service log includes a 12:10 release. Counting it early would add one available unit and change 18 of the 32 decisions per variant. The revised supplier rule affects quantities in 12 of 16 superseded trials per variant and changes eight decisions. We report these separately because a correct refusal can hide a counting error.

## What to try next

Sol's debriefs often asked for dated guidance beside the counter records. Plain readers also asked for copyable paths in the trace index. DeepSeek raised confusion between the Commons name, the hidden session and the path within that session. The watch included `.memory:shared/memory/MEMORY.md`. In 13 distinct DeepSeek trials the terminal reported an unknown session or tag named `memory`, a missing root-level `MEMORY.md` in `.memory`, or both. These are observable wrong addresses. Some readers described the file as unavailable, which goes beyond what those errors show.

I'd keep the historical citation for provenance. Teach `.trace/runs/RUN_ID/run.md` once in the trace index where readers encounter the IDs. The README already explains the layout. A command mentioning `:.trace/index.md` appeared in 91 of 96 trials. We tested the example in memory, so moving it to the index still needs a check.

For the next matched trial, hold navigation constant. Compare a pinned reminder alone, the same pin with a short instruction to check for later changes, and the pin with a runnable view of subsequent turns. Include the same unrelated work even when the rule stays in force. Check whether the reader opens the applicable bulletin, whether it promises too much and what verification costs. Rotate the affected sites so that Port and the supplier are less tightly coupled. This tests how far the existing tools can take us before adding a new way to manage memory.

## Verification and cost

Local lab protocol `3269324`, Nontainer `2e4f256` and agex 0.18.2. Only synthetic tasks and histories went to OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214`. The longest of the 96 trials took 17 of the 40 allowed calls. The context limit was 500,000 bytes with compaction disabled. Grading preceded the separate tool-free debriefs.

| Stage | Calls | USD |
| --- | ---: | ---: |
| Readers | 738 | 1.24236 |
| Debriefs | 96 | 0.64776 |
| Total | 834 | 1.89012 |

The shared $6 ledger settled with provider costs for all 512 DeepSeek calls and estimates from reported Sol usage. Re-exporting from the saved runs produced identical CSVs. Raw traces, debriefs and stores remain local and outside Git.

[Offline replay](../docs/replay/memory.md#round-37-with-longer-conversations) · [Scenario](../src/agex_lab/round37.py) · [Grader](../src/agex_lab/round36_audit.py) · [Reference checks](../src/agex_lab/round36_review.py)
