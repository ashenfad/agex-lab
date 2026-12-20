# Round 43 · Explicit review status and repeat notices

[Plan](round-43-plan.md) · [Grouped scores](round-43.csv) · [Reader trials](round-43-trials.csv) · [Matched differences](round-43-pairs.csv)

**Keep revision-specific notices and an explicit message when review catches up.** They fixed two repeat-delivery problems in the scripted test. Announcing a matching head to fresh readers had little measurable effect on effort. Keep the runnable command available when a source changes.

## When the source was unchanged

We compared three presentations of the same watched memory across 16 matched cases, eight per model. There were two batches with four rental counters each. The historical pin, supplier records and task stayed fixed. Every reader answered all three business fields correctly, retrieved the governing bulletin and cited it.

| Watch guidance | Saw governing index row | Model calls | Input tokens | Reader USD |
| --- | ---: | ---: | ---: | ---: |
| No extra message | 16/16 | 86 | 407,364 | 0.152 |
| Runnable index check | 16/16 | 79 | 410,289 | 0.141 |
| Explicit unchanged status | 14/16 | 82 | 384,813 | 0.142 |

The third condition added one line.

```text
cedar has no new commits since this review.
```

Compared with silence, status used fewer calls in six cases, the same in seven and more in three. Compared with the index check, it used fewer calls in four, the same in six and more in six. Both models contributed to the small differences. Sol used 32, 28 and 30 calls respectively. DeepSeek used 54, 51 and 52.

Seeing an index row in tool results can include a pinned index. Only seven of the 16 status readers submitted the literal unpinned index command, yet 14 received the row and all 16 retrieved the source ruling. The task explicitly asked for current records and exact source references, and the watch delivered its contents as untrusted data. We did not isolate the effect of either instruction.

## When a correction reversed the decision

We selected all eight Round 42 combinations where the replacement bulletin would reverse the right pickup decision. Each case ran with the old change notice and with a revision added. The new line used the full head in place of the placeholder.

```text
cedar has changed since review (now <revision>). Check for later changes in `ws-git show cedar:.trace/index.md`.
```

| Change notice | Saw new index row | Retrieved correction | Exact answers | Calls | Reader USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 8/8 | 7/8 | 7/8 | 50 | 0.084 |
| With revision | 8/8 | 8/8 | 8/8 | 47 | 0.092 |

The original-notice DeepSeek reader at Port saw the new entry, then cited the earlier ruling at turn 10. It counted four quarantined pumps twice and accepted a ten-pump order with only nine available. Its matched reader opened the replacement at turn 26 and declined. One error in eight pairs gives little basis for ranking the notices on accuracy. Calls fell in four pairs and rose in four. The largest difference was 18 versus nine calls in another case.

## What changed for a returning session

The [scripted comparison](../tests/test_round42.py) ran both policies against the same sequence of committed changes, with ordinary turns between them.

| Event | Old automatic notice | Revised notice |
| --- | --- | --- |
| First source change | Change and command | Change, revision and command |
| Second change before review | Silent | New revision and command |
| Curator advances only its cursor | Generic line removal | Explicit unchanged status |
| Another change after review | Fresh warning | Fresh revision and command |
| Repeat turn with no change | Silent | Silent |

Adding the revision changed the text compared by the additions watch. Once the review cursor caught up, the explicit status replaced the warning. No extra model call was needed to compute either message. The test covers successive changes with intervening reader turns. Multiple commits between reader turns can still coalesce. The comparison concerns Cedar's committed head. It cannot establish the accuracy of the curator's interpretation or the state of an external service.

## Reader feedback

Sol readers again suggested putting the effective rule and its provenance in the operational guide. DeepSeek readers mentioned discoverability of trace files and preferred direct references. One reader that missed the correction asked for a stale-commit warning despite having received the change notice and opened the live index. Its actual answer cited the superseded record. Treat these debriefs as suggestions and use the recorded actions to establish what happened.

## Verification and cost

The local lab protocol `7a3a93b` reused copies of [Round 42](round-42.md) stores with editable Nontainer `6707231`. The scripted rehearsal and live run each used 48 unchanged and 16 corrected trials. Both live comparisons used OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214`. These are single draws on a familiar development scenario. We excluded unrelated updates and non-flipping corrections. All live readers were fresh. Repeat delivery was tested offline.

The 344 reader calls cost $0.609724. The 64 tool-free debriefs cost $0.371000. All reservations settled at $0.980724 against the $6 cap. OpenRouter reported costs for all 257 DeepSeek requests. Sol costs are usage estimates. We reopened source references on copies, checked the actual delivered watch text and matched inputs, reconciled the ledger, and reproduced all three result files byte for byte. The Round 42 export also reproduced unchanged. Raw stores, transcripts and feedback remain local outside Git.

[Replay](../docs/replay/memory.md#round-43-with-explicit-review-status) · [Study](../src/agex_lab/round43.py) · [Analysis](../src/agex_lab/round43_review.py)
