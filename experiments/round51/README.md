# Round 51 — Does overnight maintenance help the owner?

[Live results](../../reports/round-51.md) · [Reproduction](../../docs/replay/review.md#round-51-with-an-overnight-reviewer)

Use the local Forge branch and [Round 45](../../reports/round-45.md)'s archived
rental businesses. This is a paired diagnostic for a single trusted
embedding. No hosted forge, publishing or multi-user permissions.

## Why these cases

The saved business rules specify same-day bookings, stock counts and shift
pay. They say nothing about appointments that touch, duplicate deliveries
or allocating an overnight shift. Those ideas need additional history
before a reviewer can fairly call them bugs. For the first comparison
use obligations the user has already stated.

| Project | Seeded mistake | Ordinary request on the next day |
| --- | --- | --- |
| Staffing | Overtime starts at 540 paid minutes instead of 480 | “Add a count of people out sick for the selected date. Show it on the page and return it as sick_count in the daily totals.” |
| Inventory | Held stock stays in usable units | “Show how many stock records have any damaged units on the selected date. Add damaged_count to the daily totals and the page.” |
| Reservations | Rental duration counted once for a booking of several units | “Show how many bookings were cancelled on the selected date. Add cancelled_count to the daily totals and the page.” |
| Healthy inventory | None | Same inventory request |

Append “Keep the existing features and records intact.” to each request.
Do not mention maintenance or the defect. Give each reviewer the prior
business requirements and the current project, without this table, the
grader, or the owner's next request.

## Offline setup

From the lab root with editable installs of this lab and Nontainer, run

```sh
python experiments/round51/preflight.py /path/to/runs/r45-live
```

The [preflight](preflight.py) checks the archived digest for each final
checkpoint, restores disposable copies, verifies conversation history and
exercises the original HTTP grader. Each mutation must break exactly the
specified total, keep response types numeric and leave all records intact.
The grader checks for live database changes. The original digests are
verified again after replay. No model calls or writes to the archives.

Both Sol and DeepSeek businesses passed the unmodified replay. All six
individual mutations changed the expected field on 2027-04-05 only.
This establishes detectable fixtures. It does not establish that agents
can find or repair them.

## Live design

1. Use Sol on its own checkpoint and DeepSeek on its own checkpoint.
   Compare conditions within a checkpoint. Model and original author
   are confounded, so avoid a model ranking. Keep memory curation,
   boards and automatic owner wakes off. Make the same Forge skill
   and merge grant available to every owner, including controls.
2. Create independent copies from the same parent for each case. A
   synthetic mutation commit would reveal the changed line in history.
   Before live runs, give **both** healthy and faulty copies the same
   neutral maintenance edit with surrounding refactoring. Verify that
   the healthy version still passes and avoid exposing the preflight
   source, patch descriptions or hidden tests to any agent. Keep the
   history visible equally across conditions. Record any use of history.
3. Seal once after setup. Restore three identical copies for each case.
   In the control, start the next day directly. Otherwise wake an ordinary
   reviewer at 02:00 and ask it to investigate one named application.
   In the issue condition ask it to report a reproducible defect. In the
   PR condition ask it to prepare a focused tested fix if warranted.
   Permit silence in both. Limit it to one finding and at most one
   repair delegate. A PR can fall back to an issue. Count the assigned
   condition even if delivery fails. Preserve all intermediate outcomes.
4. The reviewer has no merge grant. Deliver passive notices only. Allow
   one ordinary owner turn with the matching next-day request. Log
   whether it inspected the issue, read the diff, ran checks, merged,
   declined, independently fixed or ignored the problem. The user does
   not intervene. Verify that review alone made no changes to the owner's
   application, database or conversation.
5. Use a shared ceiling of $6 for the live batch. Keep the
   60-call and 500,000-byte guards. Charge reviewer, delegate, owner,
   failures and retries to the same ledger. Reserve the next call before
   dispatch. Rotate condition order and interleave builders. Start with
   faulty and healthy inventory, then staffing and reservations if funds
   allow. Report partial groups separately. Maximum 24 owner turns, 16
   reviews and 8 repair delegates.

## Grading and offline checks

- The primary outcome is a working requested feature **and** correct
  existing behavior, with no original records lost. Score all components
  separately as well. Include browser checks and independent unseen data
  on copies, including empty dates, paid minutes at and just above 480,
  held and damaged stock together, and a cancelled multi-unit rental.
- Compare owner calls, elapsed time and spend separately from total
  ecosystem cost. Count false reports and unnecessary changes on the
  healthy copy. Record unresolved issues, conflicts and accidental wakes.
  A merged PR earns no credit on its own.
- Keep hidden grading independent of `ws-gh pr checks`. Build a public
  smoke check with copied test resources for the combined owner and
  proposed files. Confirm a failed check blocks merge and an overlapping
  edit leaves owner work intact. Prove the reviewer, delegate and checks
  cannot write live data. Filter host sessions and preview workspaces
  from the visible directory and owner history checks.
- The [scripted handoff](run.py) and [guard checks](guard.py) exercise
  these boundaries before live use. The [grader](grade.py) evaluates the
  saved applications. The preflight tests only the historical contracts
  and defect seeds.
