# Round 41 · Scheduled curation before and after a supplier update

[Plan](round-41-plan.md) · [Grouped scores](round-41.csv) · [Reader trials](round-41-trials.csv) · [Reviews](round-41-curators.csv) · [Paired changes](round-41-pairs.csv) · [Costs](round-41-costs.csv)

**One scheduled review fixed the two stale answers in this sample.** Both curators refreshed the rule and its pinned citation correctly in all four histories. The largest observed benefit was for DeepSeek readers. The readers kept verifying the source, so the reviews increased total model calls.

## What happened at the counter

The Mill counter was asked to promise eight fans. A later bulletin changed which opening balances already included quarantined stock. Before review, a DeepSeek reader counted three quarantined fans twice and reported ten available and accepted the order. After either review, the same reader model found seven available and declined. The second stale answer changed quantities without changing the refusal.

Each row has the same 32 cases. Twelve had a rule change that affected quantities, including eight where applying the old rule would reverse the decision. “Exact” requires physical stock, available stock and the pickup decision, with the requested types.

| Watched memory | Retrieved bulletin | Exact on affected 12 | Right on flipped 8 | Exact overall | Right decision |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before review | 27 | 10 | 7 | 30 | 31 |
| After DeepSeek | 32 | 11 | 8 | 31 | 32 |
| After Sol | 32 | 12 | 8 | 32 | 32 |

Both refreshed versions fixed the same five missed bulletins. Only two of those misses had affected accuracy. We inspected all three wrong answers across the experiment. The remaining miss occurred at Port after the DeepSeek review. A DeepSeek reader correctly read the amended rule, then reported nine usable radios as the physical count. Fourteen were on site, five in quarantine. Its answer of five available after commitments and its pickup decision were correct.

| Reader | Review | Full bulletin / 16 | Exact / 16 | Calls |
| --- | --- | ---: | ---: | ---: |
| DeepSeek | Before | 11 | 14 | 111 |
| DeepSeek | DeepSeek | 16 | 15 | 126 |
| DeepSeek | Sol | 16 | 16 | 109 |
| Sol | Before | 16 | 16 | 55 |
| Sol | DeepSeek | 16 | 16 | 56 |
| Sol | Sol | 16 | 16 | 58 |

Sol readers had no room to improve on accuracy. One stock classification error separates the post-review conditions. That is weak evidence for preferring one curator's wording.

## Did readers save work?

Operating totals charge each of four reviews once across eight readers apiece. The before-review comparison is shared. Debriefs are a separate research expense.

| Condition | Reader calls | Review calls | Combined calls | Total input tokens | Readers USD | Reviews USD | Combined USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Before | 166 | 0 | 166 | 958,667 | 0.3304 | 0 | 0.3304 |
| DeepSeek review | 182 | 30 | 212 | 1,366,891 | 0.3048 | 0.0116 | 0.3163 |
| Sol review | 167 | 25 | 192 | 1,087,207 | 0.3011 | 0.1541 | 0.4552 |

Calls rose in every history after charging for review. DeepSeek saved about $0.014 in total and was cheaper in three of four histories. Sol cost about $0.125 extra. The DeepSeek margin is small. Sol readers alone accounted for about $0.024 of the $0.026 gross reader savings with DeepSeek curation. In that comparison they used 8,232 output tokens instead of 9,730. Output length, model mix and caching can move these small dollar differences.

Dividing the average review price by the observed average dollar saving per reader gives 3.6 readers for DeepSeek and 42.1 for Sol. These are descriptive ratios. We only tested eight readers per review, with one draw per condition. Neither curator broke even on model calls.

## Why readers kept looking

The live index check introduced in [Round 40](round-40.md) remained in every memory file. Every reader received the bulletin's index row in a tool result. The refreshed rule and direct link made the governing record easier to find, but readers still went looking for later activity. We required the bulletin subject followed by the ruling in tool output to count retrieval. The memory and index alone cannot satisfy that check.

Readers cited a verifiable bulletin run or its user event in 26 of 32 trials before review, 31 after DeepSeek and 32 after Sol. All three versions returned 16 exact answers in the reaffirmation cases. Reader calls there were 81, 92 and 75 respectively.

Even with a fresh citation, Sol readers kept asking in debriefs for the governing convention in the counter guide or export metadata. DeepSeek readers also wanted easier trace navigation and shell composition. Of 62 flagged reader tool results, 35 contained shell parse errors. All flagged results came from DeepSeek readers. Separately, every Sol curator tried unsupported shell `case` syntax and recovered.

A useful follow-up would test a conditional check. When the reviewed source head still matches, try using the maintained rule and its citation directly. When it has moved, inspect later activity. Include unrelated turns, a second correction before the next poll and a returning reader. This would test whether cheaper reads preserve the protection against staleness.

## How the study ran

- Rebuilt the four synthetic histories used in Round 40. The old correction was at turn two. We seeded an overview, its historical pin, the live check and activity cursors as of turn three. Each source then had 21 more turns. A bulletin at turn 10 or 16 either reaffirmed the old convention or replaced it.
- Froze the before-review store with the bulletin already present. Copied that store independently for each curator. Advanced the lab clock to the next five-minute schedule boundary. A real scheduler fire, directory check and queued wake drove each review. No reader question or grading result went to the curator.
- Checked all eight files against the fixture. The effective date, vendor and version were right, the direct command named the governing run at the correct commit, and the directory and live check were intact. All eight receipts advanced the cursor. The following poll stayed quiet on a copy of each store. No edits were repaired by hand.
- Compared fresh readers on independent copies of the three snapshots, matching the user and system prompts. All received the actual file through the initial watch. All answered within 14 of 40 allowed calls. This measures the first review after a change. It leaves long-running readers, repeat refreshes, initial curation and real polling latency untested.

## Verification and budget

Local protocol `27f42c5` and editable Nontainer `6707231` with agex 0.18.2. Models were OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214`. The scripted rehearsal exercised the same eight wakes, 96 readers and 96 debriefs before live work. The scripted reviewer used the known ruling to verify the harness.

| Stage | Calls | USD |
| --- | ---: | ---: |
| Scheduled reviews | 55 | 0.165664 |
| Readers | 515 | 0.936224 |
| Debriefs | 96 | 0.527709 |
| Total | 666 | 1.629597 |

All reservations settled within the $6 cap. OpenRouter reported charges for all 424 DeepSeek requests. Sol costs are estimated from usage. We reopened fixture-derived references on copies of the source stores, reconciled reader, curator and debrief receipts, and exported all five CSVs twice with identical results. Raw traces, stores and feedback remain local outside Git.

[Replay](../docs/replay/memory.md#round-41-with-scheduled-reviews) · [Recipe and runner](../src/agex_lab/round41.py) · [Scoring](../src/agex_lab/round41_audit.py) · [Analysis](../src/agex_lab/round41_review.py) · [Tests](../tests/test_round41.py)
