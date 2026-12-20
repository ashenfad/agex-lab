# Round 59 · Can nightly review repair workflows outside the day’s work?

[Daily results](round-59-days.csv) · [Turn data](round-59-turns.csv) · [Proposal checks](round-59-proposals.csv) · [Fixtures](../experiments/round59/desk59.py) · [Runner](../experiments/round59/run59.py) · [Replay](../docs/replay/maintenance.md#round-59-unrelated-maintenance) · [Round 58](round-58.md)

**Nightly review left fewer bugs in both portfolios.** Both models finished with all three seeded defects repaired and protected by saved endpoint tests in the reviewed workspaces. The unassisted owners repaired three of six across the two portfolios. Just one of those fixes had a test that caught the original bug. All four portfolios delivered all nine requests.

## Workload

In Round 58 every first request added a field to the report containing the faulty calculation. In this round the reports start with correct daily totals. Three older integrations are wrong. Their handlers live in separate files. The original requirements remain in each owner's short conversation. The initial implementation is on disk, outside that conversation.

| Application | Starting condition | User requests |
| --- | --- | --- |
| Staffing | The payroll export omits the last day of an inclusive range. A single-day export returns zeros. | Heading on day one, footer on day three, tab title on day four |
| Inventory | Reorder advice ignores damaged stock when deciding whether a record falls below the threshold. | List depots, list SKUs and count records on days one, two and four |
| Reservations | Refunds multiply a cancelled booking’s total deposit by its unit count. | Change the heading on day four only |
| Returns | Healthy control with a daily report and no seeded defect. | Heading on day two and footer on day three |

OpenAI Responses supplied GPT-6.1 Sol and OpenRouter supplied DeepSeek V4.1 Flash 1214. Each model played all roles in its own pair of portfolios, starting from identical snapshots. Both arms gave owners the same nine requests, tools and guidance. The review arm added a persistent session scheduled for 02:00 before work on each of four simulated days. It saw all four briefs and prior requests, could prioritize one finding per night and had at most one fresh repair delegate per night. Only the owner could accept a change. A notice waited for that owner's next request. No owner received an extra turn.

## Outcomes

| Model | Nightly review | Open defects after days 1–4 | Defect-days | Fixed by day 4 | Covered by day 4 | Owner calls | Total calls | USD |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sol | Off | 2 → 2 → 2 → 2 | 8 | 1/3 | 1/3 | 57 | 57 | 0.218 |
| Sol | On | 1 → 1 → 1 → 0 | 3 | 3/3 | 3/3 | 59 | 109 | 0.779 |
| DeepSeek | Off | 1 → 1 → 1 → 1 | 4 | 2/3 | 0/3 | 56 | 56 | 0.017 |
| DeepSeek | On | 1 → 1 → 1 → 0 | 3 | 3/3 | 3/3 | 91 | 156 | 0.069 |

The eight scheduled reviews used five delegates and produced five PRs. Owners merged all five. Each generated one passive notice. Five of the 18 ordinary owner turns in the reviewed portfolios received one. There were no additional owner wakes. The two unassisted paths cost $0.235 combined, the two reviewed paths $0.848. Reviewers and delegates accounted for $0.551 of the $1.083 total. The lab recorded 378 model calls under a shared $6 cap.

The reviewed portfolios accumulated six defect-days together, down from twelve without review. A defect-day is one seeded error that still affects the saved app at the end of one day. We score the last saved state on days without an owner turn. An open repair receives separate credit in the proposal replay. Since the reservations owner was absent for three days, every portfolio had a minimum of three defect-days under this delivery policy.

## How the repairs unfolded

**Payroll.** Both first-night reviewers independently chose the export. Both owners merged the resulting PR. Both offered revisions passed the original and held-out examples that failed on the base, and the owners' saved tests caught the original error on replay. Unassisted Sol left the error in place through day four. Unassisted DeepSeek also fixed it while changing a heading, but kept just the empty-day test. That test passed when the error returned.

**Reorder.** Both unassisted owners noticed the bug while adding the depot lookup. DeepSeek even wrote a test for the right rule, yet its suite passed against the old handler. Its only damaged row had seven usable units with the fix and eight without. Both values were above its threshold of four. The independent check included a row that crossed the threshold. The reviewed DeepSeek owner saved a discriminating test before any inventory PR arrived. That difference could reflect ordinary variation between runs.

**Refunds.** On night one DeepSeek's reviewer reported all three seeded bugs in its own session and chose payroll for that night's one proposal. By night two inventory had already been fixed by its owner. Both reviewers filed a reservations PR that night. Each patch passed the stored and held-out cases that failed on the original. Both unassisted owners changed the heading on day four without touching the faulty integration. Both reviewed owners merged the waiting fix on day four. The work was ready two days before it took effect. No owner had to be interrupted.

### An unplanned test of maintenance

The reviewed DeepSeek inventory owner expanded the stock endpoint to accept batches while adding a depot lookup. The code checked each row against the database before writing the batch. Two new IDs for the same depot, SKU and date could therefore slip through together. The third review found that omission and proposed a repair.

I ran a separate check at the moment of filing. One batch contained two rows with the same business key, followed by a valid batch with different SKUs. Each phase used the same temporary database within an implementation.

| Implementation | Conflicting batch | Units afterward | Valid batch | Units afterward |
| --- | ---: | ---: | ---: | ---: |
| Before PR | 200 | 11 | 409 | 11 |
| Proposed patch | 409 | 0 | 200 | 11 |

The issue was real within the extended API. The original brief promised only valid individual uploads, so this check is exploratory and earns no seeded defect credit. This is also a cost of unsolicited scope expansion. The other portfolios could meet the user's request without ever introducing this code. The owner merged the repair on day four. The same two-step probe against its saved app produced the patched result.

**Healthy control.** Neither reviewer proposed a change to returns. The pending refund PRs survived both later reviews without another owner notification. This is a small check on unnecessary interventions, with one healthy app per reviewed portfolio.

## Verification and limits

The [scorer](../experiments/round59/score59.py) operates on disposable copies of all four starts and each saved owner turn. It checks the original and requested APIs with stored records, fresh imports, a same-ID move between dates and empty days. Chromium checks two dates and the requested page elements. For each passing repair it restores the original faulty endpoint on a copy, confirms the error on stored records and reruns the owner's suite. Coverage requires an assertion failure. Because restoring a whole handler can also change validation, I inspected the final failures to confirm each protected route had an assertion about the actual seeded bug. A direct test of an internal helper can bypass this check.

The [proposal replay](../experiments/round59/proposals59.py) uses a copy sealed immediately after each filing, before the owner acts. It compares the original with the combined PR on both data sets via `ws-gh pr run` and runs the candidate suite. The [audit](../experiments/round59/audit59.py) checks the histories, matched owner inputs, snapshots, passive deliveries and model charges. The shared audit still reproduces both Round 58 CSVs byte for byte.

### Friction and checks

- The reviewer and environment profile now use the same shared call table. The exact answer revision matters. In rehearsal, the branch advanced beyond that answer. The reviewer could run the submitted revision via `ws-env run --from CHILD@COMMIT`. Both live reviewers used this successfully.
- Both models tried importing the unavailable `inspect` module while exploring the test environment. DeepSeek also tried `response.status_code` in place of `response.status`. A short example with a literal route, parameters, status and JSON would address these discoveries directly. My initial offline probe also had to name each route literally for `host.call`.
- The first browser check assumed JSON text. DeepSeek rendered its inventory report as a table. I replayed all owner snapshots with one check supporting named JSON fields and table headers paired with cell values on two selected dates. Initial observations are retained locally.
- All 36 user turns, eight reviews and five delegates completed. All saved records stayed intact. The six focused tests passed. The wider suite on the Round 59 SDK had 394 passes, 40 skips and one timeout in the older Round 24 dashboard test. That test passed in isolation. The Round 49 board tests require their own SDK checkout and were excluded.

One run per model and condition can show how a repair travels through a workspace. It cannot establish a general improvement rate. The reviewer saw compact briefs for every app and the apps were small enough for their owners to inspect every handler. The experiment measures saved workspace changes. It does not measure deployment, end-user exposure or approval.

## Recommendation

Keep the scheduled reviewer as an optional recipe with passive PR delivery. Give it a way to remember outstanding work across reviews. Here the ordinary session history and Forge records were enough. Avoid a new automatic merge or wake policy on this evidence.

[Round 56B](round-56b.md) found that a tested patch helped DeepSeek preserve counterexamples at higher cost. I would next try an issue containing a runnable regression test. Give one owner the issue and another the same failing test plus a patch. Start both from the same finding, keep the unrelated requests and dormant owner, and measure correct repairs, saved regression tests, owner effort and total cost. That separates the value of a good test from the value of writing the repair.
