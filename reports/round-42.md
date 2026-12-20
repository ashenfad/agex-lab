# Round 42 · Flagging activity since the last memory review

[Plan](round-42-plan.md) · [Grouped scores](round-42.csv) · [Individual trials](round-42-trials.csv) · [Matched differences](round-42-pairs.csv)

**Automatic notices matched unconditional checks on accuracy. Unconditional checks used fewer calls.** Both guided groups answered all 48 cases correctly. A working command seems useful even when a source has no new activity. For now, keep the runnable check in the recipe. Test an explicit “unchanged since review” status before committing to a new SDK feature.

## Results

Each row below covers 16 fresh readers. Exact answers require the right typed values for physical units, promiseable units and the pickup decision. A bulletin read requires the subject and applicable ruling in a tool result. The index measure looks for the governing run ID and subject on one line. On unchanged sources it can include an index at the reviewed commit.

| Source history | Guidance | Exact | Retrieved ruling | Saw index row | Model calls | Input tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Unchanged | Always | 16 | 16 | 16 | 78 | 446,088 |
| Unchanged | Automatic | 16 | 16 | 15 | 97 | 552,657 |
| Unchanged | Trust | 16 | 16 | 15 | 103 | 551,215 |
| Unrelated activity | Always | 16 | 16 | 16 | 93 | 626,876 |
| Unrelated activity | Automatic | 16 | 16 | 16 | 94 | 707,425 |
| Unrelated activity | Trust | 16 | 16 | 15 | 83 | 400,386 |
| New correction | Always | 16 | 16 | 16 | 88 | 530,680 |
| New correction | Automatic | 16 | 16 | 16 | 82 | 515,003 |
| New correction | Trust | 12 | 12 | 13 | 101 | 530,392 |

### A visible commit was insufficient

Of 16 corrected cases per condition, the new rule changed stock quantities in 12 and the decision in eight. Automatic and always both got all 12 quantities and all eight decisions right. With no guidance, readers got eight of 12 quantities and four of eight decisions right.

The four misses all used obsolete figures and cited the previously governing bulletin. Each reader had seen the new Cedar head in the directory as well as the older pin in memory. Three never received the replacement bulletin's index row. One saw its subject but missed the ruling. Two readers offered stock they couldn't supply, and two declined orders they could fill. All four mistakes came from the first batch, three from DeepSeek and one from Sol. The batches differ in memory wording, supplier change, position of the correction and stock values. We cannot attribute this clustering to a particular curator or generalize a failure rate from it.

For example, at Ridge, Vale v2 now excluded quarantine from the opening figure. Both unguided readers reported nine available drills and declined an order for ten. The correct count was 13. Both guided conditions found the replacement bulletin and accepted the order.

### Silence did not save work

Across unchanged sources, automatic used 19 more calls than always. Ten matched readers made more calls, five tied and one made fewer. DeepSeek accounted for 16 of the extra calls. Although the literal unpinned index command appeared in only six automatic trials versus 14 with always, nearly everyone still got the index row. Other routes included pinned reads and shell loops. Silence left the reader without an explicit signal that a comparison had already happened.

On unrelated activity, automatic and always had almost the same call count. Both involved more work than trust. A revision comparison is inherently sensitive to unrelated updates. On genuine corrections, automatic saved six calls versus always, a small difference across 16 matched readers. Overall the two guided strategies differ by 14 calls and about two cents.

The debriefs again included requests to put the active convention directly in the ledger guide or a linked, versioned reference. DeepSeek also reported trouble composing shell commands while searching history. Its readers accounted for all 78 flagged tool results, including 41 containing a parse error. Command substitution restrictions appeared in 33 results. We counted actual error messages separately from reader recollections.

For a follow-up, try a positive status such as “Cedar has no new commits since this review” beside the pin when the heads match. Keep the index command available when they differ. Use a separate, revision-aware status for returning readers, so each newly observed head can be identified and a cleared warning can be explained. A matching head establishes that the source has stayed put. It cannot establish that the curator interpreted it correctly.

## What readers saw

We copied two reviewed Round 41 stores. DeepSeek wrote the first batch's memory and Sol wrote the second. Both recorded Lark v2 as the only supplier feed that excluded quarantine. The four counter questions, Commons primer, watched text and pinned citation were identical within each matched triple. Only the guidance added to the initial watch varied.

| Condition | When the reviewed head matched | When the source moved |
| --- | --- | --- |
| Always | Ask the reader to check the live index | Same |
| Automatic | No guidance | Name the changed session and suggest the live index |
| Trust | No guidance | No guidance |

The lab removed the earlier unconditional check from every stored copy and supplied these lines in the watch view. Always used the existing instruction.

```text
Before applying this rule, check for later changes in `ws-git show cedar:.trace/index.md`.
```

The automatic notice was the same for every change to Cedar.

```text
cedar has changed since review. Check for later changes in `ws-git show cedar:.trace/index.md`.
```

Trust means the absence of a check instruction. Readers remained free to verify their sources. In particular, automatic and trust gave identical prompts on unchanged sources. Their differences illustrate run-to-run variation. A missing head or missing review entry yields an unknown status in the prototype. We tested that case offline.

We used three source histories. The first ended at the review. The second added five unrelated turns. In the third we replaced one of those turns with a second supplier bulletin, at turn 26 or 28 of 29. It superseded the reviewed bulletin at turn 10 or 16. The correction applied before the next scheduled review. No notice disclosed which change mattered. Each history had 16 matched triples, two reader models × two batches × four counters. Each combination ran once in randomized order.

## Returning readers

The live comparison used fresh readers. In a separate scripted test, a returning reader received a passive notice on its next ordinary turn when only Cedar changed. A subsequent turn stayed quiet. The curator's file and revision stayed untouched.

Two edge cases matter for an ongoing session. A second change before review left the warning text identical, so the additions watch suppressed it. When the curator caught up by advancing only its cursor, the watch reported “Lines removed. No new lines.” The next change after review triggered another notice. The [returning reader test](../tests/test_round42.py) captures this sequence.

This is a lab-only prototype. It decorates the shared lookup before the watch compares text. It reads the curator's saved cursors and checks three visible branch heads without a model call. It assumes a fixed catalog and isolated copies. A production implementation would need consistent reads of memory and review metadata, visibility checks and useful status transitions for returning readers.

## Cost and verification

The local protocol was `a42c9a7` with editable Nontainer `6707231`. We used OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214`. We reused [Round 41](round-41.md) reviews and incurred no new curator charges. Reader costs were $0.452 for always, $0.475 for automatic and $0.498 for trust. The histories were equally weighted by design. Actual workspace activity could have very different proportions.

| Stage | Calls | USD |
| --- | ---: | ---: |
| Readers | 819 | 1.424743 |
| Debriefs | 144 | 0.863885 |
| Total | 963 | 2.288628 |

OpenRouter reported costs for 614 DeepSeek calls. Sol costs are estimated from usage. All reservations settled below the shared $6 cap. All readers answered within 13 of 40 calls. We checked the delivered watch against the assigned condition, matched task and system inputs, reopened known references on copies of each store and reconciled receipts. Two exports produced identical CSVs. Scripted rehearsals succeeded using both live and scripted Round 41 stores. All raw stores, transcripts and feedback remain local outside Git.

[Replay](../docs/replay/memory.md#round-42-with-conditional-notices) · [Prototype](../src/agex_lab/round42.py) · [Grading](../src/agex_lab/round42_audit.py) · [Analysis](../src/agex_lab/round42_review.py)
