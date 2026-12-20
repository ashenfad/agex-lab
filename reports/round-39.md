# Round 39 · A runnable watch command and a mounted Commons path

[Plan](round-39-plan.md) · [Results](round-39.csv) · [Individual trials](round-39-trials.csv) · [Paired changes](round-39-pairs.csv)

**Show the mounted path in the human-readable listing.** It helped both readers find the file. DeepSeek also used a runnable watch command when we showed it. Neither change improved exact business answers overall. The more consequential error was verifying an old correction without checking for a later one.

## Results

Each row represents 32 trials, split evenly between Sol and DeepSeek. All 128 readers received the full initial watch and encountered the assigned listing in terminal output. The control was rerun alongside the variants.

| Display | Visible address errors | Wrong address in command | Used watch read | Used cat on mount | Memory returned by tools | Retrieved latest rule | Exact answers | Right decisions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unchanged | 4 | 5 | 0 | 12 | 16 | 31 | 30 | 31 |
| Watch hint | 1 | 2 | 12 | 6 | 18 | 26 | 29 | 29 |
| Mounted path | 0 | 2 | 0 | 24 | 25 | 25 | 29 | 31 |
| Both | 0 | 1 | 8 | 18 | 26 | 27 | 30 | 30 |

### The listing changed how both models read memory

With the path in the listing, 42 of 64 readers used `cat` on the mount, up from 18 of 64. Sol went from 13 to 22 of 32 and DeepSeek from five to 20 of 32. The file heading appeared in tool output in 51 of 64 trials with paths and 34 of 64 without. Every reader had already received the file through the watch.

All five visible address errors were from DeepSeek with the original listing. All concerned the contribution name `memory` being used as a session ID. Each reader subsequently retrieved the memory file. The zero visible errors with the mounted path deserve a caveat. Three readers still submitted a wrong address and redirected stderr to `/dev/null`. Counting literal incorrect commands changed the comparison from 5 vs 0 to 7 vs 3. No observed mistaken literal command preceded the listing.

### The watch hint gave DeepSeek a direct route

DeepSeek ran `ws-watch read` in 12 of 16 hint-only trials and eight of 16 with both changes. It never used the command without the hint. Sol never used it in any condition. All 20 calls containing the command returned the memory heading. One followed a visible error. With both changes DeepSeek could choose either route, and it used `cat` on the mount in seven trials, up from zero with only the hint.

With the watch hint, visible errors fell from four to one across 64 cases per side. The variants with a mounted path had zero on both sides. On the original listing the four control errors disappeared, but one new error appeared on a different task. These are small counts. The comparison suggests a change in how readers navigate, with little evidence that offering both routes further reduces errors.

### Effort and accuracy

| Display | Model calls | Input tokens | Tool results flagged as errors | Reader cost |
| --- | ---: | ---: | ---: | ---: |
| Unchanged | 198 | 1,062,796 | 38 | $0.32016 |
| Watch hint | 191 | 973,441 | 18 | $0.31032 |
| Mounted path | 202 | 1,133,450 | 26 | $0.32753 |
| Both | 193 | 1,015,235 | 14 | $0.32676 |

The watch hint reduced calls from 400 to 384 and input tokens by 9% across the two listing formats. The mounted path raised calls from 389 to 395 and input tokens by 6% across the two watch formats. Tool errors include unrelated shell and trace failures. Exact answers were 59/64 on each side of each comparison.

## The bigger problem was which rule applied

In the 48 cases where the bulletin changed the quantities, readers got 39 of 40 exact answers when the ruling appeared in tool output and zero of eight without it. These groups are self-selected. All eight misses without the bulletin reproduced the old numbers exactly. All eight had retrieved the historical correction, seven had used the exact pin and seven had reopened memory. Six made the wrong pickup decision. On the 32 cases where the changed rule flipped the decision, the result was 26/26 with the bulletin and 0/6 without it.

At Port, Sol read the mounted memory file and opened the pinned historical source. It reported 13 pumps available and accepted a request for ten. A later supplier bulletin changed how to interpret four quarantined pumps, leaving only nine available. The reader had found both intended sources. Neither told it that the rule had changed.

The remaining two quantity errors were both DeepSeek control trials at Park. Both included a release recorded at 12:10 in a noon count, despite using the right supplier rule. In one case this changed the answer from refusing an order of 18 with 17 available to accepting it. Across the entire study, the models made seven wrong decisions in 128 trials.

The control retrieved the current ruling in 31/32 trials, compared with 26, 25 and 27 in the other conditions. This is a reason to track freshness alongside address errors. The sample cannot establish that the extra cues distracted readers.

## Recommendation

I'd start with the mounted path for people and agents scanning the listing. Keep the structured formats stable and check existing shell consumers before changing the first field. A script that pipes that field to `ws-commons info NAME` expects a name. If compatibility requires it, test a separate path column while retaining the alias. That layout was outside this study.

The watch hint is a useful shortcut for DeepSeek. With the mounted listing already present, adding the hint changed memory retrieval from 25 to 26 trials and left visible address errors at zero. I'd keep the existing truncation hint and prioritize the listing before putting a command on every complete notice. This trial concerns initial snapshots only.

The next question is what a reader should check *after* it finds the file. In separate tool-free debriefs, Sol readers repeatedly asked for a dated convention beside the counter guide. DeepSeek readers also suggested marking superseded guidance in memory or linking to the latest relevant run. These are suggestions, not independent measurements of effectiveness.

Keep the listing fixed and compare the old citation alone with a dated citation and a pointer to check subsequent activity in the originating session. Keep the reaffirmed cases. Measure the cost of unnecessary checks alongside missed updates and false promises. The current task makes rereading memory optional because the reader already received its full contents through the watch.

## What the readers saw

We used the [Round 38](round-38.md) supplier questions. The control in this study ran alongside the three variants. Each of 32 cases paired the same reader, counter, batch and supplier ruling in all four conditions. Both models had the same full SDK Commons primer, a complete memory file in the initial watch, and a runnable citation to the original correction. The supplier's later bulletin was at turn 10 or 16 of a 24-turn conversation. The user asked for a pickup decision and exact stock figures at noon. No question mentioned the watch or the listing.

In the **watch** condition the initial message gained one line after “Initial contents”.

```text
Read again with ws-watch read .memory:shared/memory/MEMORY.md
```

In the **listing** condition plain `ws-commons ls` printed this row, with tabs between fields.

```text
/commons/memory/    .memory    Cross-project decisions and reusable work with sources. Read MEMORY.md.
```

Control used the name `memory` in the first field. The **both** condition included the extra line and the new row. The lab wrapped two rendering functions inside the reader process. The shell and any pipes received the experimental row. JSON, JSONL, search, info and the SDK checkout stayed unchanged. We tested one contribution and a fresh reader. This does not cover ongoing diffs, withdrawal, aliases in a crowded workspace or scripts that consume the first column.

## How to read the measurements

- The primary measure follows Round 38. Count each trial with an unknown session or store tag named `memory` or a missing root-level `MEMORY.md` in `.memory` once. A lookup can fail silently when stderr is redirected.
- The secondary measure checks literal commands submitted to `ws-git` for the same wrong names, including commands with redirects. It cannot resolve shell variables or tell which conditional branches executed. Neither measure catches every possible error.
- Command columns count trials with the literal command anywhere in the submitted shell text, including batches. A watch return means a call containing `ws-watch read` returned the memory heading. A batch can contain other reads. We exclude the initial inbox when checking retrieval. Recovery requires a later tool result, separate from the first visible error.
- Exact means all three typed business fields matched. Decision checks acceptance alone. The bulletin measure requires the full applicable ruling in tool output. The ruling and memory are different sources. The latter can still be stale even if opened successfully.
- In the paired counts, lower and higher compare the second condition to the first within a case. For an error, lower means the error disappeared. All comparisons keep the original assignment. The same stories and records recur, with one draw per combination. Results are descriptive.

## Verification and budget

Local lab protocol `b7cd062`, editable Nontainer `2e4f256` and agex 0.18.2. The lab used OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214` with synthetic data. The 128 scripted rehearsals exercised both commands. For the live runs we checked the matched inputs, assigned watch text and visible listing rows, graded the answers and collected separate tool-free feedback. No reader used more than 17 of the 40 allowed calls. All returned an answer.

| Stage | Calls | USD |
| --- | ---: | ---: |
| Readers | 784 | 1.284772 |
| Debriefs | 128 | 0.735467 |
| Total | 912 | 2.020239 |

All reservations settled under one $6 budget. Costs include reported charges for all 555 DeepSeek requests and estimates from reported usage for Sol. Two exports produced identical results. Raw stores, traces and debriefs remain local and outside Git.

[Replay](../docs/replay/memory.md#round-39-with-four-address-displays) · [Display variants](../src/agex_lab/round39.py) · [Measurements](../src/agex_lab/round39_review.py) · [Tests](../tests/test_round39.py)
