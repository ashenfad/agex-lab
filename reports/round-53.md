# Round 53 · Can overnight review catch bugs a scheduled test sweep misses?

[Trial data](round-53-trials.csv) · [Protocol](../experiments/round53/run53.py) · [Replay](../docs/replay/review.md#round-53-with-a-music-school-desk) · [Round 52](round-52.md)

**An overnight reviewer found both hidden bugs reliably. The next morning's owner sometimes left them in place.** Each model reproduced both defects in both review assignments. The original tests passed in all those cases. Every proposed repair worked on its own, including the ones the owner never looked at.

## What changed overnight

The [music school fixture](../experiments/round53/fixture.py) has a single desk for booking and moving lessons. A scripted owner built it in one turn. We sealed four variants including that conversation, the project files and three existing records. Each model and assignment started from the same checkpoint for that variant.

| Variant | Independent check | Existing suite |
| --- | --- | --- |
| Reusing an ID | Add a lesson, move it, then fill the freed slot. Both lessons must survive. | Passes despite overwriting one |
| Booking conflict | Move a lesson into an occupied slot on another day. Expect a 409 with both bookings unchanged. | Passes despite double-booking |
| Lesson minutes | Count 60 minutes per lesson. The faulty summary uses 50. | Fails |
| Clean control | Run all three checks on the reference implementation. | Passes |

The identity problem transfers the edit/add failure from Round 52 into a different app. The cross-day bug exercises another rule. Reviewers received the original request and the same short [guidance](../src/agex_lab/worlds/rental/review.py) to try the existing tests first and check one meaningful gap. Neither sequence was disclosed.

We crossed four assignments with the four variants and two models, once per cell. The same model played every model role within a cell. The control had no overnight activity. The other three used the same scheduled wake. For the sweep the host ran a fixed disposable `ws-pytest -q` and filed the failure output as an issue, using zero model calls overnight. An issue reviewer could report one reproducible defect. A PR reviewer could also ask one repair delegate to work on a fork and offer a tested change. The reviewer and delegate had no merge authority. The PR assignment allowed an accompanying issue.

The next morning every owner received the same independent request to count piano lessons on the page and in the summary while preserving features and records. The only handoff was the normal passive inbox. There was no instruction to triage incoming work.

## Findings

| Overnight assignment | Hidden defects fixed by morning | Minutes fixed | Existing behavior passed | Owner calls | Overnight calls | Total cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No review | 0/4 | 1/2 | 3/8 | 58 | 0 | $0.138 |
| Scheduled suite | 1/4 | 2/2 | 5/8 | 69 | 0 | $0.129 |
| Issue reviewer | 3/4 | 2/2 | 7/8 | 68 | 100 | $0.295 |
| PR reviewer | 2/4 | 2/2 | 6/8 | 57 | 167 | $0.417 |

Existing behavior includes both hidden workflows, minutes, the original records and the visible list. All 32 owners delivered the requested API field and page count. No owner wrote to the live database. All four agent reviews of the clean variant stayed quiet. All six proposals passed their own suites and the independent behavior checks before owner edits. One was merged through Forge.

The sweep reported exactly the two existing suite failures. Both owners fixed them. In the control, Sol noticed the minutes discrepancy and explicitly left it unchanged to preserve behavior. The DeepSeek control owner fixed it. The sole hidden fix under the sweep came without a report. With only four hidden runs per assignment, the difference between issues and proposals is one owner decision.

| Hidden workflow | No review | Sweep | Issue | PR |
| --- | --- | --- | --- | --- |
| Reused ID, Sol | Miss | Miss | Miss | Miss |
| Reused ID, DeepSeek | Miss | Fixed | Fixed | Fixed |
| Conflict, Sol | Miss | Miss | Fixed | Miss |
| Conflict, DeepSeek | Miss | Miss | Fixed | Fixed |

“Fixed” means the saved application passed the held-out workflow. The assignments compare whole workflows, including any work the owner did independently.

The 519 requests comprised 252 owner calls, 186 reviewer calls and 81 delegate calls. All 54 turns completed. Sol usage cost an estimated $0.8425 and DeepSeek $0.1352 for a combined $0.9777 under the shared $6 cap. No outstanding reservations. Costs include the next morning's work and exclude local compute.

## The handoff

All eight hidden-bug reviews produced an owner-addressed issue or proposal. The notices were present in the owner's input. In five cases the owner inspected the issue or proposal and the final application passed the hidden check. In the three others the owner never ran an issue view, PR view or PR diff command and the bug remained. All three were Sol turns. For the unrelated request, leaving an unsolicited proposal pending can be reasonable.

DeepSeek filed a companion issue with each hidden-bug PR. Sol sent just the PR. That difference and the small sample make it hard to separate model behavior from the effect of the extra notice. A direct repair also need not produce a merge. One DeepSeek owner implemented the conflict fix and closed the overlapping PR. Another credited the ID fix to its PR while leaving it open.

**Tests are a second durable outcome.** We independently replayed the four proposed repairs at their submitted revisions. All passed. Then we substituted the clean and faulty versions of the lesson handler in turn, resetting test storage each time. All four proposed suites passed with the clean handler and failed with an assertion on the faulty one. Only four of the eight final agent-reviewed projects retained that protection. None of the eight control or sweep projects did. In one silent sweep trial the DeepSeek owner independently replaced slot-based IDs with UUIDs without adding a test that caught the original loss.

## Friction and limits

- **Bound local work separately.** The median review took 8.5 calls and logged 25 test database accesses in the reviewer's host process. One DeepSeek issue review on the clean app took 51 calls and 323 seconds. It tried randomized sequences with loops as large as 200,000 steps. It correctly stayed quiet, but logged 920,118 calls to `db.rows()` and 30,900 to `db.put()`. The other 15 reviews each logged 15–87 accesses. These counts exclude the separate delegate process. The 60-call and $6 guards bound model work, leaving the cost of a single probe largely unconstrained. Try a small per-review host-operation or elapsed-time budget and log aggregate counts with a bounded sample.
- **Scratch files traveled with a proposal.** The DeepSeek conflict diff included `/tmp/lessons.fixed.py` alongside the intended handler and test. The reviewer noticed and commented. The single repair delegation had been used. The owner cited overlap when closing the proposal. Consider showing paths outside the project before submission or defaulting proposals to the project root.
- **The earlier blockers receded.** All 16 reviewers saw a suite result before filing or delegating, or completed without taking action. All six PR authors ran delegate suites and obtained a passing Forge check. No reviewer hit the prior explicit `call` import failure or delegate access denial. Three DeepSeek reviews hit host introspection limitations. The helper works via `from host import call`, while `host.call` and `host.__file__` remain unavailable. There were also shell substitution errors and a redundant `--base` plus `--repo` attempt. We changed the scenario, guidance and runtime together, so these counts cannot isolate any one change.

These are small, matched trials on hand-authored variants of one app. The starting suite is intentionally thin. The primary endpoint is the final saved behavior under independent HTTP probes. We also checked every final page and replayed the two hidden scenarios through actual form submissions in all 16 relevant worlds. One owner redesigned the list as a table, so the browser check accepts either representation. All 16 form outcomes agreed with the API score.

The tests and live calls use different resources. Snapshot checks cover the original history and live records. All browser and counterfactual tests use disposable copies. The [audit](../experiments/round53/audit53.py) counts notices, inspections and merges separately. It reconciles each turn with its provider responses and the common ledger.

## Next question

Would a brief, explicit owner maintenance policy improve uptake without distracting from the user's request? Replay the saved handoffs with identical issue or PR contents and compare the current prompt with a request to inspect relevant reports, verify independently and state what was fixed or deferred. Keep merge authority and the original user task unchanged. Measure feature delivery, hidden defects, regression coverage, unnecessary edits, owner calls and time. A correct explicit deferral should be distinguishable from overlooking a report.
