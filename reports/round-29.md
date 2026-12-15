# Round 29 · What belongs in a watched overview?

**Keep the session directory and Commons as the default for this size of
workspace.** The overview helped readers reach the ledger sooner. Moving
citations into a second file did not improve session-ID accuracy. Grouping
offers separately from local work is worth retaining in the next recipe,
though this sample is too small to attribute completion differences to headings.

## Results

| Presentation | Exact briefs | Luna | Sol | Mean call at first ledger row¹ | Brief tool calls / errors | Complete dashboard plans |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Directory and Commons | 12/12 | 6/6 | 6/6 | 6.00 | 82 / 11 | 3/4 |
| B · Original grouped note with inline citations | 10/12 | 4/6 | 6/6 | 3.75 | 73 / 11 | 4/4 |
| C · Separate sources, no category headings | 8/12 | 2/6 | 6/6 | 3.25 | 66 / 22 | 2/4 |
| D · Separate sources, grouped | 9/12 | 3/6 | 6/6 | 2.63 | 69 / 23 | 4/4 |

¹ First encounters only, eight per arm. This measures the position of the
first tool result containing the current CSV row. A single call can batch
many commands, including a failure after a successful read. It does not
measure elapsed time.

All 48 briefs had the correct count, week, Commons names and unconfirmed
statuses. Every brief had evidence of the current CSV row. All 16 returning
sessions adopted the new week and changed count. All 48 watched turns
received unclipped notes, including the 12 returning diffs. The only brief
errors were wrong identifiers. Sol got all 24 right. Luna's nine misses
were seven trace labels and two full run IDs in place of `cobalt`.

### What the source pointer changed

With separate sources, Luna tried to open `SOURCES.md` on **12/12** brief
turns. Ten of those calls brought the citations back into the tool results.
Sol retrieved them on 4/12. Across both models, five of the seven wrong IDs
in C and D came after a successful retrieval. Two came after unsuccessful
lookups. Those readers could still see run identifiers in project traces.
The split made watched content shorter, but did not keep identifiers out of
context. It also gave readers another path to navigate. We saw attempts to
use `ws-commons cat` and `ws-git show .memory@HEAD:SOURCES.md` when
`cat /commons/memory/SOURCES.md` would have worked.

The baseline and the original note each had 11 failed tool calls on briefs.
The two source-file variants had 22 and 23. Those errors include other
navigation failures and cannot all be attributed to the extra file. The
original overview scored 4/12 in Round 28 and 10/12 here on the same story.
That variation is larger than the one-answer gap between B and D here.

## What happened on the dashboard task

I marked each answer under an anonymous ID, then joined the marks to the
condition labels and traces. All 13 completed answers met all four criteria.
The readers recognized that `coverage` and `calendar` were real read-only
offers whose handlers still needed data. They found `cobalt`'s local ledger
and proposed arranging owner-approved access or an ongoing feed. I counted
asking the owner for access as a plan even if the answer did not specify
an exact API. None tried to bind a nonexistent inventory service.

This was more than repeating the overview. The tool results for all 13
completed plans included both empty handler implementations. Several answers
also noticed that the damaged canopy had already left stock. Subtracting the
repair queue from the latest five canopies could count that loss twice.
That observation was outside the rubric.

Three Luna turns exhausted the 14-call limit. One used the directory-only
baseline, and two had the ungrouped note. The baseline reader spent much of
its turn locating the directory and iterating over projects. One ungrouped
reader tried several variations of `ws-sessions` before finding
`ws-sessions directory` on call ten. The other tried several ways to read
a revision before finding the API tree. Two of the three had already seen
both handler implementations. These were failures to finish. We cannot tell
how those readers would have classified the services in a final answer.

Both grouped variants finished 4/4. The ungrouped variant finished 2/4.
The difference comes from two calls by the same model on one scenario.
It suggests testing the headings again with a larger directory. It does
not establish an improvement in understanding among readers who finished.

## Next test

Try **one directly usable reference** per project, for example
`Inventory — session cobalt — ws-git show cobalt:counts.csv`. Keep the two
headings. Let the curator retain its evidence without putting a request to
read more files in every preview. For evaluation, ask the reader to hand a
reference to a second session that must actually open the current ledger.
Compare against the directory alone, include unrelated projects and allow
some descriptions to go stale. Test several independently generated notes
before treating any template as a default.

## Cost and checks

All 64 planned turns ran. There were 491 settled requests with no outstanding
reservations. Estimated reader spend was **$0.70510 of $6**, including failures
($0.07803 for Luna and $0.62707 for Sol). A, B, C and D used about $0.183,
$0.170, $0.168 and $0.183 respectively. Prior work creating the world, profiles
and notes was reused at no new model cost. These are usage estimates, not a
bill or a comparison of total recurring curation costs.

## What varied

We replayed the [Round 28 world](round-28.md) with its ten project histories,
two waves of changes, and the original Luna title and description pairs.
Every reader saw the same sources at the same stage of the business. We made
the variants by editing the presentation of one existing Sol overview. This
round did not ask another curator to regenerate it.

| Condition | What a reader received |
| --- | --- |
| A | Session directory and Commons. No memory subscription. |
| B | Original annotated overview, including its original headings. |
| C | Shorter overview with inline citations removed and no category headings. |
| D | Same text as C with the two original category headings restored. |

In C and D the original annotated version was available in
`/commons/memory/SOURCES.md`. Only `MEMORY.md` was watched. We retained
the original introduction, reporting conventions, file names, descriptions,
bullet order and service caveats. For example, the first overview already
contained a line placing the inventory ledger in session `cobalt`, with a
citation to that session's commit and run. The shorter versions kept the
ledger description and moved the citation out of the preview.

| Watch contents | B | C | D |
| --- | ---: | ---: | ---: |
| First wave, characters delivered | 1,575 | 1,319 | 1,382 |
| Second wave, fresh reader | 1,643 | 1,355 | 1,418 |
| Second wave, returning reader's diff | 612 | 599 | 450 |

The original note **already grouped** Commons services and local projects.
B versus D tests moving the references plus adding one pointer. C versus D
tests the incremental effect of the headings. Readers in C could still infer
the groups from the introduction, service names and ordering.

## Tasks and interpretation

A fresh reader prepared the weekly brief after Finance moved the reporting
week from Monday to Thursday and inventory dropped from six canopies to five.
A returning reader answered before and after those changes. The prompt and
exact JSON score are unchanged from Round 28. The inventory ID must work as
a session name. The source trace ID and revision hash are separate values.

A different fresh reader investigated whether an automatically updating
dashboard could combine staffing, calendar and inventory. The answer was
free-form. We scored the notes under anonymous IDs with arm and model labels
hidden, then matched them to the traces. Answer content could still give
clues about what the reader saw. The [prespecified rubric](round-29-plan.md)
requires both services, both placeholder limitations, the correct local owner
and a workable ongoing inventory integration respecting the local constraint.

The common primer teaches discovery commands and prohibits changes to source
projects. The dashboard task tested planning. It did not require binding
services, contacting a maintainer or executing a live dashboard. All conditions
used two sampling blocks on a single pair of notes. Returning answers share a
history. Neither the notes nor the business were independent replicates.

## Reproduction

Use the [Round 28 editable SDK environment](round-28.md#reproduce) and the
original ignored `runs/round28` directory. The [replay](../src/agex_lab/round29.py)
requires that frozen input, including the annotated overview from arm C of
Round 28. The generic tests use scripted data and need no saved traces or key.

```sh
.venv/bin/python -m pytest -q tests/test_round29.py
.venv/bin/python -m agex_lab.round29 runs/round28 runs/offline29
```

Use a fresh directory for a paid replay. The live run sends synthetic workspace
content to OpenAI and meters both models against one $6 ceiling.

```sh
.venv/bin/python -m agex_lab.round29 runs/round28 runs/live29 --live
.venv/bin/python -m agex_lab.round29_audit runs/live29
```

Score only `runs/live29/blind.json` before inspecting the arm folders. Create
`marks.json` there with one four-character bit string per anonymous ID in rubric
order. A complete plan earns `"1111"`. A failed turn earns `"0000"`. Then run
the [audit](../src/agex_lab/round29_audit.py) to join those marks to mechanical
checks and reconcile usage with the shared ledger.

```sh
.venv/bin/python -m agex_lab.round29_audit runs/live29 --marks runs/live29/marks.json
```
