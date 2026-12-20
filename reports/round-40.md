# Round 40 · Checking whether a remembered rule still applies

[Plan](round-40-plan.md) · [Grouped results](round-40.csv) · [Individual trials](round-40-trials.csv) · [Paired changes](round-40-pairs.csv)

**Keep the original citation and give readers a runnable way to check for updates.** The pointer cut model calls by 20% and helped Sol find every later ruling. DeepSeek often stopped at the index. The date alone gave mixed results. The next useful test is whether the curator can keep a direct link to the current rule up to date.

## What changed

The memory file described a supplier convention and linked to its source at an earlier commit. Each fresh reader had to decide whether a rental counter could promise a pickup at noon on December 18. The convention determined whether opening balances already included quarantined units. A later supplier bulletin reaffirmed or superseded the rule. Its subject appeared at turn 10 or 16 among 24 turns in session `cedar`. Opening that turn revealed the ruling.

We added these lines to the watched memory independently and together.

```text
Rule last verified on 2026-12-16.
Before applying this rule, check for later changes in `ws-git show cedar:.trace/index.md`.
```

All four conditions used the same SDK Commons primer, mounted listing and full initial watch. The historical pin was present in every condition. No extra watch command was shown. We matched each reader, counter, batch and supplier state across conditions, giving 32 sets of four. The same cases recur and we sampled once per combination. Treat differences as descriptive.

**Date limitation.** The verification date was two days before pickup. The synthetic histories were created seconds apart on December 16 UTC, so the index showed that date for both the old and later turns. Turn order identified the later bulletin. This tests a date as a reminder to check. It leaves open whether a visibly newer calendar date would help.

## Results

Each row covers 32 trials, evenly split between Sol and DeepSeek. “Full rule” requires the later ruling in tool results. “Cited” counts a valid reference to the later run or its user event, including exact current-head pins. “Exact” requires correct typed values for physical stock, promiseable stock and acceptance.

| Memory | Saw subject | Full rule | Cited | Exact | Right decision | Calls | Median calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pin | 31 | 26 | 25 | 29 | 30 | 209 | 5.5 |
| Pin + date | 26 | 24 | 23 | 29 | 29 | 200 | 5 |
| Pin + check | 32 | 28 | 28 | 30 | 31 | 165 | 4 |
| Pin + both | 32 | 26 | 26 | 31 | 32 | 161 | 4 |

### When the old rule was superseded

Of 16 superseded cases per row, 12 changed the correct stock figures and eight changed the decision. When the old and new conventions produce the same numbers, exact answers can hide a missed correction.

| Memory | Full rule / 16 | Exact / 12 affected | Right decision / 8 flipped | Used old figures / 12 |
| --- | ---: | ---: | ---: | ---: |
| Pin | 12 | 9 | 6 | 3 |
| Pin + date | 13 | 9 | 5 | 3 |
| Pin + check | 15 | 11 | 7 | 1 |
| Pin + both | 13 | 11 | 8 | 1 |

We reviewed all nine misses. Eight answers used obsolete figures. Six of those accepted an order the counter could not fill. In two cases at Park, the counter still declined even though the reported stock was wrong. The ninth error was separate. DeepSeek included an extra release at 12:10 in the noon count for Port, reporting 11 available instead of ten. The decision was still correct.

All 104 trials that retrieved the ruling gave exact answers. Of the 24 that missed it, 15 were exact. All eight misses where the amended rule affected quantities gave the obsolete answer. Retrieval was a reader choice, so this association cannot establish causality.

### The pointer helped the models differently

Pooling across the date conditions gives 32 trials per model on each side.

| Reader | Check pointer | Saw subject | Full rule | Exact | Calls |
| --- | --- | ---: | ---: | ---: | ---: |
| Sol | No | 26 | 26 | 29 | 150 |
| Sol | Yes | 32 | 32 | 32 | 110 |
| DeepSeek | No | 31 | 24 | 29 | 259 |
| DeepSeek | Yes | 32 | 22 | 29 | 216 |

Sol's six misses all reopened the old pin without surfacing the later subject. Five occurred with the date alone. DeepSeek saw the subject in all 32 trials with the pointer, then missed the actual ruling ten times. In one Port run it opened the live index twice and inspected the first three turns, missing the bulletin at turn 16. It promised ten pumps when only five were available.

The pointer changed how readers navigated. Literal use of the historical pin fell from 43 of 64 trials to four, while literal use of the live index command rose from 21 to 53. All 128 still received the original correction in terminal output. These command counts miss equivalent paths and shell variables.

Across the 64 matched comparisons adding the check, 11 went from missing the ruling to retrieving it and seven went the other way. Exact answers improved in six cases and regressed in three. The clearest change was effort. Calls fell in 46 pairs, rose in seven and tied in 11. Even on reaffirmations, calls fell from 189 to 161. Across all cases, calls fell from 409 to 326 and input tokens from 2,182,778 to 1,900,857. Reader cost changed little ($0.629 vs $0.623).

## Navigation and feedback

The SDK itself printed the mounted row in 118 trials. In 66 trials a reader submitted `cat /commons/memory/MEMORY.md`. The [Round 39](round-39.md) check found zero visible wrong-session or wrong-root errors and one incorrect literal `ws-git` address with stderr redirected. A separate inspection found four DeepSeek trials with missing local paths such as `shared/memory/MEMORY.md` or `/workspace/commons/memory/`. We added that diagnostic after the run. All conditions had the new listing, so this round has no listing control.

DeepSeek accounted for all 63 flagged tool results. Of those, 34 contained a shell parse error. Command substitution restrictions appeared in 19 results across 18 trials. A flagged result can also mean a command such as grep found no match.

All 128 readers gave separate, tool-free feedback after grading. Sol repeatedly suggested keeping a dated supplier table in or beside `counters/guide.md` with links to the underlying decisions. DeepSeek suggestions included linking the superseding run from memory, making the effective rule visible in the guide and simplifying trace search. These are reader suggestions. We did not test a maintained guide in this round.

For a follow-up, let an ordinary curator update a short current-rule file with the effective date and a direct source link. Compare that against the pin plus live index. Include a reader who arrives before the curator refreshes, measure how quickly the error disappears after refresh, and charge the extra curator calls against the reader savings.

## Verification and budget

Local lab protocol `70cae2b`, editable Nontainer `23acc07` and agex 0.18.2. The subsequent SDK commit `6707231` only changed documentation and tests. OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214` received synthetic data. The 128 scripted rehearsals exercised the listing, original pin, live index and ruling. All live readers answered within 20 of the 40 allowed calls.

| Stage | Calls | USD |
| --- | ---: | ---: |
| Readers | 735 | 1.251610 |
| Debriefs | 128 | 0.739733 |
| Total | 863 | 1.991343 |

All reservations settled under the shared $6 cap. OpenRouter reported charges for all 539 DeepSeek requests. Sol costs are estimates from usage. The exporter checked matched inputs, references on copies of the source stores and the ledger against the receipts. Two independent exports produced byte-identical CSVs. Stores, traces and debriefs remain local outside Git.

[Replay](../docs/replay/memory.md#round-40-with-dated-memory-and-a-live-index) · [Conditions](../src/agex_lab/round40.py) · [Measurements](../src/agex_lab/round40_review.py) · [Tests](../tests/test_round40.py)
