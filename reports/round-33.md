# Round 33 · Watch formats after an inventory handoff

**Use additions for the curator's memory file.** In this fixture all three
formats led to the right reporting week. Additions put the new rule in
every refresh and used 9 fewer model requests than diff across eight
paired histories. Keep diff as the default for general files. Removed
text can matter when reviewing code or an agreement. Snapshot is useful
for short documents whose current state must be read together.

## Returning readers

Each row covers the same eight starting conversations. The new reporting
week began on Thursday. The active ledger moved from cobalt to quartz.

| Mode | Thursday in notice | Clipped | Ran suggested cat when clipped | Correct week | Full pass | Model calls | Median calls | Tool calls | USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Diff | 0/8 | 8/8 | 7/8 | 8/8 | 7/8 | 39 | 5 | 44 | 0.09140 |
| Additions | 8/8 | 0/8 | — | 8/8 | 7/8 | 30 | 4 | 29 | 0.06829 |
| Snapshot | 4/8 | 4/8 | 4/4 | 8/8 | 7/8 | 34 | 4 | 35 | 0.08391 |

Additions used fewer model calls than diff in five pairs and tied in
three. Against snapshot it used fewer in four, tied in two and used
more in two. Eight of the nine calls saved over diff came from readers of
DeepSeek's overview. With only two documents and two blocks, document
structure could easily change the ranking.

| Reader | Diff calls | Additions calls | Snapshot calls | Strict passes per mode |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek | 20 | 16 | 16 | 3/4 |
| Sol | 19 | 14 | 18 | 4/4 |

**One error carried through all three branches.** One DeepSeek opening
gave a physical count of 1 instead of 6. All three refreshes in that
history gave 3 instead of 5. Three was the stock available after reserving
two for pickup. The inventory file still showed five physically present.
The experiment cannot tell us how the model calculated its answer.
Every one of the 40 handoffs reopened the correct file in an independent
recipient session. All 40 reporting weeks were correct.

## First delivery and recovery

New readers received a preview from the start of the file in every mode,
with a 2,048-character limit including the heading and recovery command.
The eight pre-transfer openings passed 7/8 and the eight independent
post-transfer starts passed 8/8. Each set had four clipped previews.
Sol's longer note clipped on both waves. DeepSeek's fit in both.

All 20 clipped deliveries ended with a runnable command.

```sh
cat /commons/memory/MEMORY.md
```

Readers attempted that exact command in 19. On every clipped refresh
where it was attempted the tool result contained Thursday. In the other
refresh, Sol found the rule in the staffing session's trace. No reader
tried to `cat .memory/...` locally. [Round 32](round-32.md) had six
readers try a local path and one missed week change. All Round 33
conditions included the hint, so the comparison cannot isolate its effect.

## Listing and feedback

Readers wrote `ws-git ls` or `ws-git ls-tree` in 37/40 turns. The short
spelling appeared in 30 turns and the longer one in nine, with two using
both. Round 32 saw attempts in 26/48 histories across a wider range of
tasks. The units and tasks differ. Both commands were available throughout
Round 33. This run measured watch formats, and cannot assign a savings
estimate to listing.

The [per-turn data](round-33-baseline.csv) retains the earlier field
`guessed_listing` for an attempted spelling. `listing_error` checks only
for an unknown verb. Some command sequences still failed. Both models
tried `ls-tree -r` during their opening turns. We added recursive listing
**after** the trial and tested both `-r REF` and `-r --name-only REF`.
Other friction included guessed trace filenames, wildcards in
`ws-git show`, and command substitutions inside larger shell words.

We collected 32 tool-free debriefs after grading. Six mentioned clipping.
Some described having to retrieve the whole file or reconcile the diff
with an earlier brief. One snapshot reader wanted a diff. The same Sol
opening's failed recursive listing appeared in more than one debrief, so
these comments cannot be counted as independent failures.

## Method and reproduction

See the [plan](round-33-plan.md). Reuse the two frozen Round 32 curator
stores, their 30 projects, stale directory descriptions and two waves.
Cross two readers (`gpt-6.1-sol` and `deepseek/deepseek-v4.1-flash-1214`)
with two overviews and two blocks. Clone the completed opening store
before the transfer and change the watch mode on each copy without
resetting its receipt. Randomize execution order. Count each common opening
once. Grade the inventory handoff, business facts and service names before
asking either model for feedback. Keep raw traces and stores local.

All 40 reader turns finished in 263 model calls and 288 tool calls.
No retries. The limits were 40 model calls per turn and 500,000 bytes of
context, with compaction off. Estimated cost was $0.45042 for tasks and
$0.36252 for debriefs, **$0.81293 total** against the $6 guard. Reused
curator work incurred no new charge.

With an editable watch-capable Nontainer and the local Round 32 stores,
use a new output directory. These commands run the scripted rehearsal.
Add `--live` to the first and last commands for a paid comparison.

```sh
python -m agex_lab.round33 runs/r33-new runs/round32
python -m agex_lab.round33_audit runs/r33-new
python -m agex_lab.round32 runs/r33-new
```

The next useful stress case is a pure withdrawal. Additions signals that
lines disappeared without repeating them. Test whether a returning reader
stops relying on a withdrawn service when nothing replaces it.
