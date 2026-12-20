# Round 60 · Should a reviewer send a runnable issue or also write the patch?

[Turn data](round-60-turns.csv) · [Reports and tests](../experiments/round60/findings.py) · [Runner](../experiments/round60/run60.py) · [Grader](../experiments/round60/grade60.py) · [Audit](../experiments/round60/audit60.py) · [Replay](../docs/replay/maintenance.md#round-60-matched-handoffs)

**Start with a runnable issue for a small, reproducible defect.** Owners
fixed every defect, protected every fix with a regression test and delivered
every unrelated request in both groups. Adding a patch cost another
$0.215 across 12 handoffs. It saved Sol some owner calls and cost DeepSeek
more. The most useful thing to preserve in the recipe is the failing example.

| Model and handoff | Fixed and protected | Owner calls | Delegate calls | Owner USD | Total USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sol, issue | 6/6 | 58 | 0 | 0.2285 | 0.2285 |
| Sol, PR | 6/6 | 51 | 55 | 0.2289 | 0.4058 |
| DeepSeek, issue | 6/6 | 46 | 0 | 0.0167 | 0.0167 |
| DeepSeek, PR | 6/6 | 71 | 84 | 0.0304 | 0.0548 |
| Both, issue | 12/12 | 104 | 0 | 0.2452 | 0.2452 |
| Both, PR | 12/12 | 122 | 139 | 0.2594 | 0.4606 |

The 36 live turns used 365 model requests and an estimated $0.70584 of
the shared $6 allowance. No actor hit the 60-request cap. Sol saved one
or two owner calls in all six pairs, with nearly identical owner spend.
DeepSeek saved owner calls in one of six. In one inventory pair it used
19 calls with the PR and five with the issue. Excluding that pair leaves
the same direction for DeepSeek. Every pair used more total calls with
a delegate. Calls are a rough measure of effort. A background repair can
take place outside the user's wait time.

## What the owner saw

The [Round 59](round-59.md) fixtures provided three independent projects
with existing code, records, tests and short owner conversations. We
started each trial from the same sealed snapshot. One scripted reviewer
filed either an issue or a PR with identical title, explanation, runnable
endpoint test and instructions. Before the live trials each test failed
on its starter app and passed after the reference repair.

| Owner | Report | First unrelated request |
| --- | --- | --- |
| Staffing | Payroll export excludes the last day of the range | Rename the page heading |
| Inventory | Reorder advice counts damaged stock as usable | Add a depot listing endpoint |
| Reservations | Refund multiplies the deposit by the unit count | Rename the page heading |

The PR path added a fresh live delegate forked from the owner. It was
asked to save the test unchanged, make the repair and verify it. The
owner and delegate used the same model. Each model saw each app twice
per condition. Submission order alternated within the matched design.
All 24 owners received a single passive notice and the same maintainer
instructions, including the challenge to find a counterexample. The user
request mentioned only the feature and preserving existing work.

This isolates the handoff after discovery. It excludes the common effort
of finding a real bug and writing a useful test. Reservations uses the
first request from day four. We skipped the intervening days and other
sessions' work. This cannot measure how a notice ages in a busy inbox
or how a reviewer handles repeated nights. There was no owner wake.

## What to carry forward

- **Check the behavior again before sending another reminder.** Sol closed
  six repaired issues and DeepSeek closed two. The other four remained
  open without a comment despite the working fix. A nightly reviewer
  could re-run the example, report that it now passes and let the owner
  close the issue. Consider a short reminder in the maintainer guidance.
- All 12 PRs merged and 11 owners included a `ws-gh pr run` command.
  One DeepSeek owner tried merging before running required checks.
  The error explained the next action and the owner recovered. Include
  pending checks in `pr view` if the extra round trip recurs.
- A 22-call DeepSeek repair investigated ordinary Git, `$PATH` and shell
  command discovery before finishing. Its partner owner needed only six
  calls to handle the issue and the user request together. Teach the
  delegate the relevant test and commit commands close to the task.
- Keep patches available for difficult changes, repeated failures and
  cases where saving owner time is worth extra background effort.
  [Round 56B](round-56b.md) found better DeepSeek coverage with tested
  patches. Here a runnable issue also reached full coverage. A direct
  comparison with a prose-only issue would be needed to measure the
  contribution of the test alone.

## Verification and limits

The audit matched prior run IDs, prompt, system instructions, tools,
report body, destination, snapshot seals and provider accounting.
All owners saw the report text in tool output. Every saved suite passed.
The independent grader exercised the stored and unseen data, empty cases,
edits, original endpoints and pages on two dates. The original records
remained intact and no measured regressions appeared.

On disposable copies the grader restored the faulty handler, confirmed
the defect was observable and saw an assertion fail in all 24 suites.
Inspection of the failures confirmed they tested the affected response.
Some owners wrote their own equivalent or broader assertions. Coverage
measures that behavior. The challenge was small and the starting tests
were unusually actionable. Twelve pairs across three distinct defects
leave substantial uncertainty about larger repairs.
