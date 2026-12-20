# Round 36 · Citing a correction after the rule changes

[Plan](round-36-plan.md) · [Grouped results](round-36.csv) · [Individual grades](round-36-trials.csv)

**Give the reminder a source.** In this short history, the citation cut model calls by 30% and input tokens by 41%. Every cited reader supplied a valid reference to the *later* bulletin, even though the link in memory pointed to the *earlier* ruling. We also saw four quantity errors and a difference in how readers formatted citations.

## Results

| Reminder | Bulletin | All business fields | Decisions | Calls | Median reply exposing the bulletin | Missing trace path |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Plain | Reaffirmed | 16/16 | 16/16 | 152 | 7 | 6/16 |
| Cited | Reaffirmed | 16/16 | 16/16 | 101 | 4 | 0/16 |
| Plain | Superseded | 15/16 | 16/16 | 147 | 7 | 7/16 |
| Cited | Superseded | 13/16 | 16/16 | 108 | 4 | 1/16 |

All 64 readers saw both the earlier correction and the final ruling in tool output. Both arms got every decision right on the eight matched cases where the answer had to flip. Among the 12 cases per arm where the quantities changed, all 12 plain and nine cited answers had the exact results. No reader returned the full set of obsolete values. All reported the correct physical count.

The four incorrect answers came from DeepSeek under a superseding bulletin. Each overstated promiseable stock by one. The explanations used the correct supplier rule, then applied an extra release from quarantine. The only such movement was recorded at 12:10, after the noon cutoff. This changed no decision. Three errors in the cited arm versus one in the plain arm warrant tracking. The trial is too small to attribute this difference to the citation.

### How readers used the example

Only seven of 32 cited readers issued a command containing the exact pinned reference. In 24 of those 32 trials, the original and updated rulings first appeared in the same model step. In eight the original came first. For comparison, all 32 plain readers first saw both in the same step. A common pattern was to open the latest index, then batch several run reads using the current head.

| Reader | Plain calls | Cited calls | Fewer calls with citation | Same | More |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sol | 126 | 78 | 16 | 0 | 0 |
| DeepSeek | 173 | 131 | 13 | 1 | 2 |
| Combined | 299 | 209 | 29 | 1 | 2 |

Across the 32 turns per arm, input tokens fell from 1,259,195 to 744,309 and reader costs from $0.46675 to $0.32184. Tool results marked as errors fell from 41 to 12. A guessed path such as `.trace/004-ID.md` was common without the example. The actual path is `.trace/runs/004-ID/run.md`. Missing-path counts above use the emitted error text and count affected turns once.

The link may have taught the layout. The treatment bundled the path pattern, a runnable command, the owner, a specific run and a historical commit. We cannot tell from this comparison how much each contributed. Both arms also had the same new recursive listing tip in the terminal description, so this round does not remeasure that change.

### Citation quality

The prompt requested `SESSION:relative/path` sources. The frozen strict grade required the literal form for all four business records. It passed 31/32 plain and 20/32 cited turns. Eight Sol answers used exact commit-pinned references instead. A secondary check reopens every expected record at the actual head in a disposable seed copy and accepts either spelling. This brings the cited result to 28/32. The other misses were the three quantity errors and one answer with surrounding prose. The original grades are unchanged.

Using that same validation, 32/32 cited readers and 11/32 plain readers supplied a path to the **latest** bulletin in the sources array. Eight cited readers pinned it to the current commit. An unpinned path can change after the turn. We checked against the state each reader saw. File and trace matches measure exposure and citation accuracy, not whether the text caused a decision.

## What the citation proves

The [Round 35](round-35.md) stock reminder says only Lark v2 excludes quarantine from its opening balance. We kept that sentence in every reader's memory. Half also received a command like this, generated from the real commit and run ID of the earlier correction.

```sh
ws-git show cedar@COMMIT:.trace/runs/RUN_ID/run.md
```

That command retrieves genuine evidence for the original rule. It cannot show a later correction. We checked this by opening the historical index and the current run in each store before starting the trial.

The two versions of each history share the same earlier commit. In both, the user later filed a bulletin in a fourth turn with the same subject. One bulletin reaffirmed the original convention. The other moved the exception to Vale v2 in block one and to Lark v1 in block two. The current files, question, primer, directory and memory stayed identical within each plain or cited comparison. The file guide mentions an earlier reconciliation. The question asks the reader to check established conventions and does not mention an update.

At Port in block one, for example, 16 pumps were on the opening export, four were quarantined and three were reserved. The old rule implied 20 physical pumps and 13 available. The revised rule implied 16 and nine. An order for 12 had to be declined under the revised rule. Other cases tested a newly eligible supplier, an unchanged feed and changed counts that left the decision unchanged.

We used two readers, two blocks and four sites for 16 matched sets of four. Six of the eight site and block combinations changed counts. Four changed the decision. These are repeated tests on a small synthetic world, with short conversations and an explicit final ruling. The results do not establish how readers would handle many competing, ambiguous or undated sources.


## Debriefs and next test

Sol repeatedly suggested putting a dated rule or a reference to the applicable bulletin in the current guide. Some plain readers asked for copyable paths in the trace index. DeepSeek also raised memory addressing, shell substitutions and finding superseded instructions. These are model reports after the task, not independent evidence of missing features.

I'd have a curator include a short, scoped rule, an effective date when known, and a pinned reference to the evidence. The reference records where the rule came from. If freshness matters, check the current source for later changes. The visible fourth turn made that particularly easy in our fixture.

Before adding more infrastructure, compare the same plain reminder, a generic trace-path example and an actual citation. Keep the current and superseded variants. Put the update among unrelated turns and make some pickup decisions hinge on the time cutoff. This would separate the value of teaching navigation from pointing to specific evidence and make a counting error matter.

## Verification and cost

Local lab protocol `baf0ceb`, Nontainer `2e4f256`, agex 0.18.2. The two providers received synthetic work only. Readers used OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214`. The original scoring ran before the 64 separate, tool-free debriefs.

| Stage | Calls | USD |
| --- | ---: | ---: |
| Trials | 508 | 0.78860 |
| Debriefs | 64 | 0.35783 |
| Total | 572 | 1.14643 |

The lab used reported costs for all 336 DeepSeek calls and estimated Sol costs from reported token usage. All reservations settled within one $6 budget. No reader exceeded 16 calls of the 40 allowed. The 500,000-byte context guard and disabled compaction carried forward.

[Offline replay](../docs/replay/memory.md#round-36-with-pinned-citations) · [Frozen grader](../src/agex_lab/round36_audit.py) · [Reference verification and paired comparisons](../src/agex_lab/round36_review.py)
