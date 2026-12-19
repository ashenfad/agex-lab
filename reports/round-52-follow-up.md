# Round 52 follow-up · Replaying blocked review commands

All 14 commands reached their intended code after the local changes. This is
an offline replay of [Round 52](round-52.md). The original agents, grades
and cost ledger are unchanged.

| Previously blocked command | Sol | DeepSeek | Result |
| --- | ---: | ---: | --- |
| Python entry program importing `call` | 3 | 5 | Five completed, three reproduced a seeded defect with a failing assertion |
| Delegate suite before PR creation | 4 | 2 | Six passed on five distinct repairs |

Sol's assertions exposed 9 usable items instead of 5, 300 unit-minutes
instead of 900 and zero overtime minutes instead of 60. DeepSeek's
scripts printed results without assertions. In one, it printed 16 usable
items against an expected 15. A successful exit alone would miss that
discrepancy. One probe used `dir(host)`, which still omits `call`. The
explicit import composes the helper into the entry program.

## What the replay establishes

The [replay](../experiments/round52/reviewer_replay.py) uses saved command
arguments, recovers piped Python source from the reviewer trace and removes
outer shell pipelines so exit codes come from the probe. Owner runs start
from verified checkpoints. Delegate runs use copies of the final store
at the recorded offer refs, with original resource data. The jobs were
in memory, so the archived PR heads stand in for answer lookups here.
The replay checks for unchanged session heads, unchanged live databases
and test-only database access.

The [integration test](../tests/test_reviewer.py) separately uses live
local Sessions jobs with a scripted repair. A full delegate name selects
its latest completed answer even if the branch has moved. An explicit
revision must match that answer. Unrelated forks, short-name collisions
and later edits are denied. A bound service sees its own disposable
records. The owner still reviews the diff and runs independent checks.

## Using this in the next trial

The [rental review setup](../src/agex_lab/worlds/rental/review.py)
provides `review_forge(world, owner, reviewer, view)`. Keep the owner's
Commons view open and pass `calls=jobs.calls` when registering the reviewer.
Include `reviewer_guidance(owner)` in both review assignments. The
guidance and Forge skill teach the suite first, then a focused probe,
including how to address the owner. Whether this changes reviewer behavior
or call counts needs a fresh trial.

Run against the local Nontainer commit `90697b5` and an existing Round 52
archive from the lab root.

```sh
.venv/bin/python -m pytest -q tests/test_reviewer.py
.venv/bin/python experiments/round52/reviewer_replay.py runs/r52-live
```
