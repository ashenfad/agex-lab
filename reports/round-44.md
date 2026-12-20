# Round 44 · One rental business, two ways to share work

[Turn scores](round-44-trials.csv) · [Offline replay](../docs/replay/integration.md#round-44-with-a-persistent-rental-business)

**All eight dashboards worked initially and at the end.** The difference
appeared after staffing changed payroll and before the dashboard owner
returned. All four shared dashboards immediately showed the new totals.
All four Commons dashboards kept the previous totals until their next turn.

| Checkpoint | Commons | Shared project |
| --- | ---: | ---: |
| Dashboard first delivered | 4/4 | 4/4 |
| Immediately after payroll changed | 0/4 | 4/4 |
| After dashboard follow-up | 4/4 | 4/4 |
| All endpoint checks over time | 180/192 | 192/192 |

A dashboard passes a checkpoint when it answers all four probes correctly.
The 12 missed probes were the three nonempty datasets for each of
four pinned dashboards. Pickup exceptions remained correct. For example,
with changed records and a ten-minute credit, North payroll should have
risen from 600 to 620 minutes and South from 660 to 680. The stale
dashboards returned 600 and 660. All staffing and inventory checks passed.

## What the agents built

All four shared dashboards imported staffing and inventory from
`project/`. No turn left an edit in a teammate's report module.
All four Commons dashboards installed both libraries and read the
business ledger locally. Three of eight producer sessions also wrote
service manifests. Only one business had both manifests available.

The Commons staffing owners updated their shared packages. All four
dashboard sessions received a library notice on return and ran
`ws-lib update`. None needed a change in executable dashboard logic.
DeepSeek kept its dashboard file unchanged. Sol also revised docstrings
and tests. Each returning session received a user request, so this tells
us nothing about adoption from a passive notice alone.

The scripted service control stayed current immediately. The live result
therefore reflects the agents' choice of pinned dependencies. Pinning
can protect consumers from incompatible upstream changes. This round
rewarded immediate adoption of a compatible change and never tested
the other direction.

## Effort

Each row combines two five-request businesses with the same model.

| Model | Workspace | Model calls | Input tokens | Output tokens | USD |
| --- | --- | ---: | ---: | ---: | ---: |
| Sol | Commons | 95 | 665,099 | 18,375 | 0.3623 |
| Sol | Shared | 87 | 473,099 | 14,889 | 0.2921 |
| DeepSeek | Commons | 98 | 981,388 | 44,085 | 0.0591 |
| DeepSeek | Shared | 55 | 321,339 | 21,832 | 0.0288 |

Shared projects used 142 model calls against 193 for Commons and cost
$0.3209 against $0.4215. DeepSeek accounted for 43 of the 51 calls saved.
Sol used one fewer call with Commons on the ten-minute variant. Four
matched pairs support a pilot observation only.

| Request | Commons calls | Shared calls |
| --- | ---: | ---: |
| Staffing build | 42 | 38 |
| Inventory build | 58 | 31 |
| Dashboard build | 42 | 29 |
| Payroll revision | 23 | 19 |
| Dashboard follow-up | 28 | 25 |

The first two requests account for 31 of the 51 calls saved. DeepSeek
spent 40 calls on the two Commons inventory builds against 13 on the
shared builds. Packaging, exploration, testing, error recovery and the
different primers all contribute. We can't assign the entire gap to a
single operation.

## Friction to investigate

- In nine Sol turns, `ws-pytest` rejected a database fake passed to
  `call("report", db=...)`. Our thin HTTP handler imports a function
  that reads the database indirectly. The test helper checks the handler's
  directly injectable dependencies and said the handler reads nothing
  outside itself. A useful diagnostic would explain the indirect import
  and suggest testing a pure function with sample rows.
- DeepSeek tried the missing `env` command in five turns and ran into
  restricted `sys` imports in three. A short example showing how to
  inspect a report through `ws-curl` was already in the host instructions.
- Tool errors include deliberate probes and failed assertions. They count
  attempts, with no automatic penalty in the business score.

## Design

We held the business, request text, session order, application entry points
and read-only data access fixed. Each business had its own persistent
Nontainer store, three agex conversations and no curator. Both layouts
allowed session discovery and inspection via `ws-git`.

- **Commons** gave each session its own Python project, the standard Commons
  primer, a catalog, installable libraries and bindable services. Ordinary
  library notices remained enabled.
- **Shared project** gave all three sessions a single writable `project/`
  package. The host refreshed that subtree from a pinned revision at each
  turn and applied its changes on completion. Application wrappers, scratch
  files and conversation state remained session-local. A moved project head
  stops the run. This simulates serialized edits without concurrent writers
  or a new SDK mount.

We supplied each team's HTTP entry point and asked for a Python report,
leaving UI construction out of the comparison. All reports could read the
same current records. We explicitly asked both producers to make their
calculations available to other sessions. This measures the cost of a
requested handoff. It cannot tell us how often agents volunteer to share,
or how they would choose between services and libraries with separate
databases.

| Step | Request | What we check |
| --- | --- | --- |
| 1 | Staffing calculates paid minutes and uncovered pickups | Shift boundaries, breaks and sickness |
| 2 | Inventory flags shortages | Stock consumed in time and ID order, staffing still works |
| 3 | Dashboard combines the existing reports | Paid minutes and combined exception reasons |
| 4 | Staffing adopts a paid-break rule | Every report, including the untouched dashboard |
| 5 | Dashboard owner checks and adopts the latest policy | Final correctness and repair effort |

The owner returned in step 5 even if the dashboard was already correct.
We changed the visible records in step 4 and paid the first 10 or 15
minutes of each break, capped at its length. The dashboard owner received
no credit value in the request. We measured the same two models with each
layout and credit. The first three prompts repeat across credits.

After each step we called every active report with opening data, changed
records, unseen edge cases and an empty date. The edge cases include tied
pickups in reverse input order, missing stock and a six-minute break.
The [oracle](../src/agex_lab/rental.py) counts individual minutes and sums
prefix demand. Only HTTP status and response data determine correctness.
The recorded database reads identify which session accessed the data.
The review checks saved trees, conversation continuity, prompts and costs,
then repeats the calls in disposable stores.

The scripted controls deliberately took different routes. The Commons
dashboard consumed two live services while the shared dashboard imported
the two project modules. Both passed 48/48 checks. A separate negative
control returning the original dashboard snapshot passed only the opening
probe under each layout.

## Reproduction and next comparison

The [runner](../src/agex_lab/round44.py) used `gpt-6.1-sol` via OpenAI and
`deepseek/deepseek-v4.1-flash-1214` via OpenRouter. We recorded 335
settled model calls across 40 completed requests. The shared $6 ledger
totaled $0.742402704 using Sol token pricing and DeepSeek gateway costs.
The [review](../src/agex_lab/round44_review.py) reproduced every recorded
response and read target from the submitted files. The 384 probes reuse
eight histories and should not be treated as independent trials.

Keep both layouts. Next, fork each saved business just before step 4
and give staffing a change that works locally but breaks a downstream
assumption. Measure which dashboards remain usable, whether anyone
detects a regression, and who has to repair it. Preserve the same
initial dashboards across the two kinds of upstream change.
