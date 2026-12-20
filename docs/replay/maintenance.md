# Following repairs over multiple days

[Current setup](../../replay.md) · [Reports](../../reports/README.md) · [Methods](../methodology.md)

Some comparisons depend on earlier live checkpoints. Follow the input
requirements for each stage. For a self-contained rehearsal with the
released SDK, start with the [Round 60 handoff](../../README.md#try-an-overnight-handoff).
The live audit expects model charges and independently graded results.

Run commands from the repository root. Keep historical SDK installations
separate from the current lockfile. Leave provider keys unset for offline
checks. Live trials can incur charges.

- [Round 56A scheduled follow-up](#round-56a-scheduled-follow-up)
- [Round 56B paired issue and patch assignments](#round-56b-paired-issue-and-patch-assignments)
- [Round 57 paired live reviews](#round-57-paired-live-reviews)
- [Round 58 nightly portfolio](#round-58-nightly-portfolio)
- [Round 59 unrelated maintenance](#round-59-unrelated-maintenance)
- [Round 60 matched handoffs](#round-60-matched-handoffs)

## Round 56A scheduled follow-up

Use Python 3.13, the browser extra and installed Chromium. This round needs
the local Nontainer integration commit 3323622 (Forge and ws-env merged
with main at 6792c3e), Termish 0.9.0 and Sandtrap 0.10.0. Leave the archived
55C environment on its original revisions. In a separate lab environment,
point NT56 at that Nontainer worktree and install both projects editable.

~~~sh
uv pip install -e '.[browser]' -e "$NT56" 'termish==0.9.0' 'sandtrap==0.10.0'
export PATH="$PWD/.venv/bin:$PATH"
export PYTHONPATH=experiments/round51:experiments/round53:experiments/round54:experiments/round55:experiments/round56a
unset NONTAINER_KV
python -m pytest -q tests/test_round56a.py
python experiments/round56a/run56.py runs/r56a-dry
python experiments/round56a/score56.py runs/r56a-dry
~~~

The offline smoke test exercises all six starting states. Its owner merges
the four scripted revisions without implementing the piano counter, so the
four missing feature and display flags are expected. Scoring always uses
disposable copies, including for the reference and partial-handler tests.

For paid trials use fresh output and set both model keys. The two stages
share one locked $6 ledger including all repair delegates. Run review first.
Only trials with a new issue or PR get a live owner turn. Start scoring
after the reviewers finish. Add --follow to score while owners are running.

~~~sh
python experiments/round56a/run56.py runs/r56a-live --live --stage review --workers 8
python experiments/round56a/run56.py runs/r56a-live --live --stage owner --workers 8
python experiments/round56a/score56.py runs/r56a-live
python experiments/round56a/audit56.py runs/r56a-live --csv runs/r56a-live/summary.csv
~~~

The audit verifies the runner digest, the two-night history, matching
curator inputs, inbox delivery, snapshot hashes and per-turn accounting.
Use --partial for diagnostics while results are still coming in, after
the six starting states have been scored. Keep raw traces and stores local.

For the wider regression suite use `python -m pytest --ignore=tests/test_round49.py`
in the integrated environment. Run the board tests on their separate
Nontainer branch at dfc6b13 as in [Round 52](review.md#round-52-with-disposable-project-commands).
The two Round 55C tests skip on the merged subprocess interface. Use the
[original prototype](review.md#round-55c-virtual-subprocess) to run them.

## Round 56B paired issue and patch assignments

Use Python 3.13 and the local Nontainer branch at `0ae5ac8` with the
project-scoped Forge recipe, Termish 0.9.0, Sandtrap 0.10.0 and Chromium.
Use a separate editable environment from Round 56A. Set NT56B to that
Nontainer worktree.

~~~sh
uv pip install -e '.[browser]' -e "$NT56B" 'termish==0.9.0' 'sandtrap==0.10.0'
export PATH="$PWD/.venv/bin:$PATH"
export PYTHONPATH=experiments/round51:experiments/round53:experiments/round54:experiments/round55:experiments/round56a:experiments/round56b
unset NONTAINER_KV
python -m pytest -q tests/test_round56b.py
python experiments/round56b/run56b.py runs/r56b-dry
python experiments/round56b/score56b.py runs/r56b-dry
~~~

The offline runner exercises all 12 state and assignment combinations
with scripted responses. For the exact six original scenarios, add
`--starts /path/to/r56a-live/starts` to the runner. It copies sealed
snapshots and discards old score files. Without the archive it recreates
the first night and owner feedback using the same scripted workflow.

For provider calls, use a new directory with both keys set. Each trial
runs a scheduled review and a normal owner turn, including when there
is no notice. Repair delegates use the same model as the reviewer.
The shared ledger caps all calls together at $6. The reported numbers
used the original Round 56A starting states.

~~~sh
python experiments/round56b/run56b.py runs/r56b-live --starts "$R56A/starts" --live --workers 8
python experiments/round56b/score56b.py runs/r56b-live --workers 5
python experiments/round56b/audit56b.py runs/r56b-live --csv runs/r56b-live/summary.csv
~~~

Add `--follow` to start scoring in parallel after the runner creates
protocol.json. Run scoring with model keys unset. The scorer reads the
pinned Forge tag from the archived review, checks that it contains
exactly the in-project changes, then tests the saved owner project.
Each replay uses a temporary copy. The audit verifies paired inputs,
delivery, histories, snapshot digests, provider identities and charges.
Use `--partial` for interim summaries. Keep raw traces under ignored runs/.

### Candidate probes after Round 56B

For the separate offline replay use Nontainer `c3fbbe5` and the Python
paths above. Leave provider keys unset. Set R56B to the original local
Round 56B live run directory. Keep the original SDK checkout for the
protocol audit, which verifies the hash of the older Forge skill.

~~~sh
python -m pytest -q tests/test_reviewer.py
python experiments/round56b/replay_probes.py "$R56B"
~~~

The lab owner opts in via `review_forge(..., pr_run=True)`. Existing
experiments keep their original grants. The replay takes Sol's ten
Python inputs from the eight saved proposals, passes them to
`ws-gh pr run 2 -- python -` on copies of the pre-merge projects and
checks that owner files and live records stay unchanged. It also retries
the six rejected correction comments on separate copies of the merged
projects and checks the ledger. It never reruns the surrounding shell
commands or calls a model. All ten probes and six comments succeeded.
This checks the tools. A live trial is needed to measure whether agents
choose them and wait for their results.

## Round 57 paired live reviews

Use Python 3.13 with the Round 56B dependencies, Chromium and local
Nontainer revision `c3fbbe5`. The rental review factory at lab revision
`890853b` or later supports the opt-in grant. From the lab root use
the following paths and keep provider keys unset for offline work.

~~~sh
export PATH="$PWD/.venv/bin:$PATH"
export PYTHONPATH=experiments/round51:experiments/round53:experiments/round54:experiments/round55:experiments/round56a:experiments/round56b:experiments/round57
unset NONTAINER_KV
python -m pytest -q tests/test_round57.py
python experiments/round57/run57.py runs/r57-dry --workers 3
python experiments/round57/score57.py runs/r57-dry
~~~

The rehearsal scripts all three starts and both branches. For new paid
trials use an empty run directory and set the OpenAI and OpenRouter keys
only for the runner. The $6 spending guard spans both models and includes
delegates. The two reviews use simulated scheduler ticks. Wall time and
model outputs vary.

~~~sh
python experiments/round57/run57.py runs/r57-live --live --workers 8
unset OPENAI_API_KEY OPENROUTER_API_KEY
python experiments/round57/score57.py runs/r57-live --workers 5
python experiments/round57/audit57.py runs/r57-live --csv runs/r57-live/verified.csv
~~~

Use `--follow` on the scorer after the runner creates the manifest for
concurrent grading. It verifies and copies each sealed project before
testing it. Audit only the original archived run with the original code
and dependencies. Use `--partial` without CSV output while it runs.
The first reviewer and any delegate appear once per pair. Later rows
carry only their own costs. Never add the first review twice.

For the exploratory replay of the six literal Python inputs from the
original live run, use the following command without provider keys.
It extracts only the submitted Python from the observed command forms
and executes it in disposable test environments.

~~~sh
python experiments/round57/replay57.py runs/r57-live --csv runs/r57-live/replayed.csv
~~~

## Round 58 nightly portfolio

Use the Round 57 environment, including Nontainer `c3fbbe5`, Python 3.13 and
Chromium. Use a new directory each time. For the scripted rehearsal leave
provider credentials unset. This runs all four nights and exercises a
reviewer's repair fork, the owner's checks and a merge.

~~~sh
export PATH="$PWD/.venv/bin:$PATH"
export PYTHONPATH=experiments/round51:experiments/round58
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY
python -m pytest -q tests/test_round58.py
python experiments/round58/run58.py runs/r58-dry
~~~

For a **new paid trial** supply the OpenAI and OpenRouter keys to the first
command only. The $6 guard covers all four paths including any delegates.
One path per model has nine ordinary requests, the other adds four scheduled
reviews. Owners can read passive messages only on their ordinary turns.
The runner checks the frozen protocol and previous snapshots. Do not retry
an interrupted provider turn in the same directory.

~~~sh
python experiments/round58/run58.py runs/r58-live --live
unset OPENAI_API_KEY OPENROUTER_API_KEY
python experiments/round58/score58.py runs/r58-live --workers 2
python experiments/round58/score58.py runs/r58-live --recheck
python experiments/round58/audit58.py runs/r58-live
~~~

Offline scoring restores temporary copies of the start and all 36 owner
snapshots. The optional `--follow` starts grading as snapshots become
available. Run sequentially on busy machines to reduce browser contention.
The separate `--recheck` repeats a failed two-date browser record check once,
retaining its original observations. Grades compare API responses to the
rental oracle, then rerun saved suites with a corrected API and with one
legacy defect at a time. Mutation results measure coverage at the HTTP
boundary. A unit test that bypasses that boundary can still be valuable.

The audit checks the original manifest, world chain, previous turns, matched
owner inputs, deliveries, model identities and charges. It emits `turns.csv`
and `days.csv` in the run directory. A review row includes its delegate,
while `stage_usd` excludes that delegate. Each daily row includes cumulative
spend. Use only the final day per path for total cost. Use `--partial` on
the audit to verify completed live stages without grades or CSV output.

For the separate, scripted check of `ws-env` access to a delegate's saved
revision, run `python experiments/round58/delegate58.py` without keys. It
compares the original in-memory sessions table and the same session wired
to the store's shared table. The live runner preserves the original wiring.

## Round 59 unrelated maintenance

Use the same Python 3.13, Nontainer `c3fbbe5` and Chromium setup as Round 58.
Keep the previous experiment folders importable. The scripted trial verifies
the schedule, exact delegate revision and owner handoff. Scripted owners only
acknowledge feature requests, so their snapshots are unsuitable for scoring
feature completion.

~~~sh
export PATH="$PWD/.venv/bin:$PATH"
export PYTHONPATH=experiments/round51:experiments/round58:experiments/round59
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY
python -m pytest -q tests/test_round58.py tests/test_round59.py
python experiments/round59/run59.py runs/r59-dry
~~~

For a **new paid run**, restore the OpenAI and OpenRouter keys for the first
command only. Use an empty run directory. Each of the two models plays all
roles in its pair. The $6 guard includes the repair delegates. Four simulated
nightly ticks precede the nine user turns in each reviewed portfolio.
Only the first command below makes provider calls.

~~~sh
python experiments/round59/run59.py runs/r59-live --live
unset OPENAI_API_KEY OPENROUTER_API_KEY
python experiments/round59/score59.py runs/r59-live --workers 2
python experiments/round59/proposals59.py runs/r59-live
python experiments/round59/audit59.py runs/r59-live
~~~

The scorer can also follow an active trial with `--follow`. It reads only
sealed snapshots. It compares all original API contracts and current
requests against the stored records, new fixtures, and a cross-date edit.
It checks the page on two dates. For each corrected integration with a
passing suite it restores the faulty handler on a disposable copy and checks
whether a saved test fails an assertion. The original bug must also be
observable with stored records. Direct tests of helper functions can escape
that substitution.

To replay snapshots produced before table support, use
`python experiments/round59/score59.py runs/r59-live --replay-views`.
It retains initial observations and uses the same JSON and table checks
as a clean run. The reported experiment replayed all 36 owner snapshots.

The separate proposal replay opens each new PR in a copy of the workspace
at filing time. It inspects the diff before invoking `ws-gh pr run`. It tests
both the original and the candidate against two datasets, including the
affected integration and the ordinary totals, and runs the candidate's suite.
Results go in `proposals.csv`. For the unplanned inventory batch PR,
`batch_base` and `batch_pr` each contain the status and stock total after
a conflicting upload, followed by the status and total after a valid upload.
Use `--partial` to inspect completed reviews during a trial. The script
reuses the checks for each sealed snapshot when the probe code is unchanged.

The audit uses the shared Round 58 checks for histories, deliveries,
matching and accounting. It writes `turns.csv` and `days.csv`. Daily rows are
cumulative, and review rows include their delegate. `active_defects` tracks
the two integrations whose owners were active before the final day.
`coverage` lists repaired routes protected by endpoint tests. A day without
an owner turn carries that owner's previous score forward.

## Round 60 matched handoffs

For the original study, use the Round 59 setup with Nontainer `c3fbbe5`
and Chromium. Activate the lab environment, then run the offline rehearsal
from the repository root.

~~~sh
export PYTHONPATH=experiments/round51:experiments/round58:experiments/round59:experiments/round60
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY
python -m pytest -q tests/test_round60.py
python experiments/round60/run60.py runs/r60-dry
~~~

Each report's test must fail on the starter app and pass on the reference
repair. The rehearsal checks six single-notice deliveries with scripted
actors. The scripted owner acknowledges the request and makes no repair.

For live trials restore the two provider keys in the same environment and
choose a fresh output directory. Only the first command calls providers.
The shared $6 allowance includes repair delegates. Each live actor gets
up to 60 requests. The reviewer follows a script.

~~~sh
python experiments/round60/run60.py runs/r60-live --live --workers 4
unset OPENAI_API_KEY OPENROUTER_API_KEY
python experiments/round60/grade60.py runs/r60-live
python experiments/round60/audit60.py runs/r60-live
~~~

The grader supports `--follow` on a running experiment. It reuses the
Round 59 browser, API and regression probes on copies of sealed snapshots.
The audit verifies paired inputs and history, reports and notice delivery,
the source of the delegate and model charges. Use `--partial` for a running
tally. Only the completed audit writes `turns.csv`.
