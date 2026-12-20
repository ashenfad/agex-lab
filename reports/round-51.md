# Round 51 · Does overnight maintenance help the owner?

[Trial data](round-51-trials.csv) · [Replay](../docs/replay/review.md#round-51-with-an-overnight-reviewer) · [Scenario](../experiments/round51/README.md) · [Runner](../experiments/round51/run.py) · [Audit](../experiments/round51/evaluation/audit.py)

**All 24 owners shipped the feature and preserved the existing business
rules.** Every owner who started with a defect fixed it, including the six
who received no review. Reviewers produced useful work, but it cost more
and did not reduce the owners' aggregate effort.

| Overnight assignment | Passed | Owner model calls | Reviewer + delegate calls | Total calls | Owner cost | Total cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 8/8 | 78 | 0 | 78 | $0.353 | $0.353 |
| File an issue if warranted | 8/8 | 85 | 116 | 201 | $0.437 | $0.639 |
| Offer a tested fix if warranted | 8/8 | 88 | 141 + 41 | 270 | $0.400 | $0.713 |

These are totals over eight matched projects per condition. Removing the
two healthy cases still leaves 62, 72 and 74 owner calls respectively.
Median owner wall times including healthy cases were 38, 48 and 46 seconds.
Provider latency and concurrent workers make small time differences hard
to interpret.

## What got used

Each model returned to its own [Round 45 business](round-45.md). We restored
a separate copy before each condition. A scheduled reviewer had the prior
requirements and read-only access to the project. It could file a finding
or, in the proposal condition, ask one fresh delegate to fix the application.
Passive notices waited for the user's next request. No owner woke overnight.

| Project | Regression | Next user request | Sol response to PR | DeepSeek response to PR |
| --- | --- | --- | --- | --- |
| Stock | Usable count included quarantined units | Count records with damage | Fixed locally | Fixed locally |
| Staffing | Overtime started at 540 paid minutes | Count people out sick | Merged | Merged |
| Bookings | Duration ignored the number of units | Count cancellations | Inspected and fixed locally | Merged |
| Healthy stock | None | Same stock request | No proposal | No proposal |

- All 12 reviews of faulty projects identified the intended defect.
  All four healthy reviews stayed silent. That is a small negative control
  on one kind of application.
- In the issue condition, every affected owner opened the report and five
  of six closed it. DeepSeek fixed the booking problem and left its issue
  open.
- All six proposed revisions independently passed their own tests and
  the [original and unseen HTTP checks](../experiments/round51/evaluation/offers.py).
  Four owners inspected their PR with `view` or `diff`. Three ran checks
  and merged. Both inventory owners fixed the bug without invoking
  `ws-gh`. Both received titles describing the problem. The traces cannot
  tell us how much those notices influenced the fixes.
- The three unmerged PRs stayed open. Sol's booking proposal included a
  new regression test. The owner read its diff and made its own edits
  without taking the delegate's added test file. DeepSeek's inventory
  reviewer filed an issue alongside its PR, leaving two open records
  for one resolved problem.

## What made the control strong

**Every seeded defect already broke a test written by the original agent.**
We established this by running `ws-pytest -q` on disposable copies of the
eight starting projects. Both healthy starts passed. All 24 owners invoked
`ws-pytest` and all 24 final suites passed in independent replay.

The next request also touched precisely the daily totals where we placed
each bug. Returning owners had their original conversations and code.
Even a reviewer who correctly diagnosed the problem was often duplicating
work the owner would do anyway. There was no measure of harm avoided by
catching a defect earlier while the owner was away.

During preflight we found Sol already reported total damaged units. We
changed both models' stock task to count *records* with damage before any
live call. DeepSeek's staffing app already tracked sick shifts under another
key. The new `sick_count` contract was checked consistently. Compare each
model's conditions within its own codebase. One run per cell, repeated
projects, and different original implementations preclude a model ranking.

## Friction and design implications

1. **Every PR author tried to run `ws-gh pr checks`.** All six received
   the owner-only refusal. In three DeepSeek traces a later command in
   the same shell call succeeded, hiding the failure from the top-level
   error flag. The audit checks the returned text too. The highest-value
   UX change is to let the author see a check result tied to a revision.
   Keep the owner's decision separate and avoid giving an author access
   to owner resources. Recheck the combined tree before landing.
2. **Reproducing a bug was harder than reading it.** Fifteen of 16
   reviewer turns hit an import error, missing Python path/module state,
   or unavailable `exec`. The reviewer had a mounted source tree and
   no app database or app test tools. Agents copied modules, fabricated
   host objects and tried ordinary CPython tricks. Five reviewers used
   `ws-git log` or `show`. Two tried a two-ref `ws-git diff`.
   A disposable app test environment would address the recurring need.
3. **Closing the loop needs attention.** An owner should be able to say
   “already fixed here” and close an offer with an explanation. The
   existing comment and close commands suffice for a teaching trial.
   Automatically closing by file overlap would risk hiding useful work.

## Verification and cost

The [grader](../experiments/round51/grade.py) exercised saved and fresh
records, three dates including an empty day, the 480/481-minute boundary,
held and damaged stock together, and cancelled multi-unit bookings. Each
owner passed the original HTTP checks, the new API field and the labelled
page count on both dates in both browser datasets. No live business
records changed. The owner heads and passive inbox policy were checked
before each user turn.

The first separate proposal replay incorrectly replaced a database object
while the open application still held its old binding. We reopened the
application on the new fixture and reran all six proposed heads. The
owner grader already opened a fresh session for each dataset. The public
PR check was a copied-data GET smoke test. Hidden grading used its own
fixtures.

The ledger reconciled all **549** requests across 24 owner, 16 reviewer
and six delegate turns. GPT-6.1 Sol used 202 calls ($1.5368 estimated
from usage). DeepSeek V4.1 Flash 1214 used 347 ($0.1683 reported by
OpenRouter). Total $1.7051 against the shared $6 limit. No outstanding
reservations or interrupted turns. The limit was 60 calls per turn and
500,000 bytes of request context. Raw transcripts and databases stay local.

## Next comparison

Start with a cheap scheduled test sweep. Report a failure with the
reproduction and let the owner decide whether to request a fix. To test
the distinctive value of an agent reviewer, use defects uncovered only
by a new cross-record invariant and give the owner unrelated work in a
different part of the app. Measure correct behavior **before** that owner
returns as well as afterward. Compare a deterministic test report against
the reviewer and the no-review control.
