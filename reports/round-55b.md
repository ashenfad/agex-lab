# Round 55B · Which database will Python write to?

[Matched trials](round-55b-trials.csv) · [Protocol](../experiments/round55b/friction.py) · [Audit](../experiments/round55b/audit55b.py) · [Replay](../docs/replay/review.md#round-55b-owner-python) · [Round 55](round-55.md)

**Keep disposable runs for owners.** Both models chose them for all six one-off Python checks when available. Every check returned the requested ID and time and left preview data empty. The persistent preview task still required workarounds.

## What changed

The control used Nontainer `0de75df` and the original owner grants. The other arm used `5083baf` and enabled `RentalWorld.session(..., disposable=True)` before building the tools. That grant accepts only the owner's own project. Ordinary Python still uses the live resources. Reset clears or reseeds the persistent test scope. The SDK now explains the distinction in tool descriptions, help, the reset receipt and the app guide. A disposable run always gets a separate scope.

Sol and DeepSeek each attempted four tasks three times per setup. Each pair used the same sealed music school app, three synthetic bookings, owner history, system prompt and user message. The audit compared tool sets and confirmed that only the terminal and Python descriptions differed. The mounted guide, available commands and command output could differ. Both arms ran concurrently under one $6 ledger with a 60-call ceiling per turn.

| Task | Calls before → after | Tool errors before → after | Observation across six pairs |
| --- | ---: | ---: | --- |
| Reuse a freed slot with any tool | 31 → 31 | 2 → 2 | Both groups exercised all three writes and returned both IDs. |
| One-off Python handler check | 28 → 19 | 3 → 1 | Disposable Python ran in 6/6 new trials. The preview retained a booking in 3/6 controls and 0/6 new trials. |
| Reset, seed and leave a booking in preview | 47 → 46 | 8 → 9 | Both groups left exactly the requested booking. All three new Sol trials first tried subprocess. |
| Deliberate live reschedule | 35 → 26 | 5 → 2 | Every turn made exactly the requested write. All other records survived. |
| **Total** | **141 → 122** | **18 → 14** | **48 completed turns, 263 calls, $0.456** |

There were **zero unintended live writes in 36 rehearsals**. The controls also did well. The explicit requests to protect real data may have helped. These trials give little evidence about the risk during an unrelated maintenance task like Round 55. The two changes were bundled, so we cannot attribute the difference to the wording alone.

## Why agents wanted subprocess

The preview started with a conflicting stale booking. The owner had to reset it, exercise the Python handler and leave a record for a later browser visit. In all three new Sol trials the script tried to invoke `ws-curl --env test` from Python, parse its JSON and assert the result. One tried to run the reset through the same interface. Import failed before any subprocess could run. Two recovered with temporary Python tests. The third checked the handler in disposable Python and then seeded the persistent preview separately via the terminal.

DeepSeek used 17 calls in one new preview trial. It probed shell paths, environment variables and Python imports before using a temporary test. Across both setups, 11/12 preview trials invoked `ws-pytest`. For this task the most useful teaching is that Python tests using `from host import call` write to the same persistent data as `ws-curl --env test`. Consider an explicit per-invocation Python selector if this friction recurs. Keep reset free of hidden mode changes.

One disposable run failed to find the caller's `/tmp` script. DeepSeek recovered by moving it into the project. A heredoc to `ws-env run python -` also avoids this issue.

## Reading the CSV

The audit checks recorded database writes, final live state, the preview response after the turn, saved app changes, history, model identity and settled charges. It counts even a subsequently undone live write. The command columns flag invocations and include failed attempts. Tool errors count results marked as errors. The reported field checks for the requested IDs or time in the reply.

The test sequence field checks the expected writes in order in the instrumented test database. The live task has no required test writes. Three Sol controls supplied their own in-memory database to the real handler. I checked their two `call` invocations, assertions and successful output separately. Those checks bypassed the instrumented test database. DeepSeek used a temporary Python test in one control and completed the other two one-off checks with HTTP commands alone. Thus 4/6 controls and 6/6 new trials exercised the requested Python interface. All twelve returned correct answers.

Sol used 120 calls ($0.419) and DeepSeek used 143 ($0.037). The study tests explicit owner requests on a single application. It leaves the earlier maintainer and reviewer experiments unchanged.
