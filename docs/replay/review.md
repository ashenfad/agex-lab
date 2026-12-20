# Reviewing an application and proposing repairs

[Current setup](../../replay.md) · [Reports](../../reports/README.md) · [Methods](../methodology.md)

Round 51 starts from two private Round 45 stores. Its fixture digests
identify the original inputs. You can still run the scripted tests without
them. Later sections use a music school application and earlier versions
of Forge and the Python environment. Round 55C needs an archived prototype.

Run commands from the repository root. Keep historical SDK installations
separate from the current lockfile. Leave provider keys unset for offline
checks. Live trials can incur charges.

- [Round 51 with an overnight reviewer](#round-51-with-an-overnight-reviewer)
- [Round 52 with disposable project commands](#round-52-with-disposable-project-commands)
- [Round 53 with a music school desk](#round-53-with-a-music-school-desk)
- [Round 54 with release requests](#round-54-with-release-requests)
- [Round 55 with matched patches](#round-55-with-matched-patches)
- [Round 55B owner Python](#round-55b-owner-python)
- [Round 55C virtual subprocess](#round-55c-virtual-subprocess)

## Round 51 with an overnight reviewer

[Design and fixture rationale](../../experiments/round51/README.md) · [Findings](../../reports/round-51.md) · [Per-trial results](../../reports/round-51-trials.csv)

Use the editable Nontainer Forge branch at `7c5f5d6`, agex 0.18.2 and
the app/browser dependencies. The local run used Python 3.13, Sandtrap
0.9.0, Termish 0.8.0 and kvgit 0.5.3. Start from the original sealed
Round 45 stores under `runs/r45-live/{sol,deepseek}/07/world`. The
[fixture digests](../../experiments/round51/preflight.py) identify the exact
archives. New model runs will create different stores. No historical
stores, provider keys or transcripts are in the repo.

```sh
# These tests also run without the archives or models.
.venv/bin/python -m pytest -q tests/test_round51.py
# The remaining commands need the two local archives.
.venv/bin/python experiments/round51/preflight.py runs/r45-live
.venv/bin/python experiments/round51/setup51.py runs/r45-live runs/r51-live
.venv/bin/python experiments/round51/run.py runs/r51-scripted --starts runs/r51-live
.venv/bin/python experiments/round51/guard.py
```

The scripted control includes an intentional database write on the
delegate's copy. The separate guard verifies a failed check, a write
during a GET on a scratch copy and a conflicting owner edit. The
[runner](../../experiments/round51/run.py) verifies owner heads, database
contents and passive delivery before the next user turn. It records
the full trial in a new directory and refuses to overwrite an incomplete
attempt. Live mode needs OpenAI and OpenRouter credentials. The following
command spends money and shares one locked $6 ledger across all workers.

```sh
.venv/bin/python experiments/round51/run.py runs/r51-live --live --workers 4
```

Recheck saved submissions offline. The graders use fresh database
bindings between saved records and unseen imports. The audit verifies
the exact prompts, model identifiers, history, notifications, request
accounting and sealed hashes. The UI check reads the displayed count
beside a matching label on each date. Inspect alternate label wording
in `evaluation.json` before interpreting failures on new runs.

```sh
export PYTHONPATH=experiments/round51
.venv/bin/python experiments/round51/evaluation/replay.py runs/r51-live
.venv/bin/python experiments/round51/evaluation/tests_replay.py runs/r51-live
.venv/bin/python experiments/round51/evaluation/offers.py runs/r51-live
.venv/bin/python experiments/round51/evaluation/audit.py runs/r51-live
```

The last command writes `runs/r51-live/audit.csv`. Each proposed answer
is tested at its original head, independently of whether the owner
merged it. This requires retaining the delegate sessions in the trial
copies. A successful smoke check alone does not establish correctness.

## Round 52 with disposable project commands

[Findings](../../reports/round-52.md) · [Trial data](../../reports/round-52-trials.csv) · [Integration](../../experiments/round52/run52.py)

Use the Round 51 lab environment with the editable Nontainer spike
`a573d5d`. The board tests in `tests/test_round49.py` use their separate
SDK branch `dfc6b13`. Run those in the Round 49 environment.
The remaining tests can use the spike.

```sh
.venv/bin/python -m pytest -q tests/test_round51.py tests/test_round52.py
export PYTHONPATH="$PWD/experiments/round51"
.venv/bin/python experiments/round52/preflight52.py runs/r51-live
.venv/bin/python experiments/round52/run52.py runs/r52-scripted
```

Preflight checks the original eight sealed starts and suite outcomes
from Round 51. It also grants disposable writes, verifies cleanup and
refuses a run against the hidden ledger. The scripted handoff uses an
unmodified inventory project with a passing suite. The live comparison
requires the archived Round 51 manifest, start directories and turn input
files. The following command spends money via OpenAI and OpenRouter under
a single $6 ledger. Use a fresh output directory for a new comparison.

```sh
.venv/bin/python experiments/round52/run52.py runs/r52-live --live --workers 6
```

The runner reuses Round 51's matrix, scheduled review, delegate, owner
and model accounting code. It copies only sealed starts and records
disposable command attempts and returns in each local result. The
reviewer's profile selector admits the named owner project. Checks run
`ws-pytest -q` with fresh test data. Owner and reviewer terminal inputs
are compared against the archived baseline. The older audit requires
completed turns by default. Round 52 also counts reviewer turns that
reached the documented call limit, checking the exact failure and label.

Grade completed trials offline using the same PYTHONPATH.

```sh
.venv/bin/python experiments/round51/evaluation/replay.py runs/r52-live
.venv/bin/python experiments/round51/evaluation/tests_replay.py runs/r52-live
.venv/bin/python experiments/round51/evaluation/offers.py runs/r52-live
.venv/bin/python experiments/round52/audit52.py runs/r52-live
```

The [audit](../../experiments/round52/audit52.py) writes `runs/r52-live/audit.csv`.
The failure-before-action field requires a failed suite in both the
runner records and a tool result returned before the first delegation
or filing command. `review_python_friction` keeps Round 51's error-flag
rule. `review_python_all_outputs` also catches messages in pipelines.

The separate browser replay checks the unseeded edit/add collision on
the original DeepSeek stock UI. It resets a test database, submits three
form actions and reads the saved rows after each. UI changes can require
different selectors. This finding does not affect the matched score.

```sh
.venv/bin/python experiments/round52/collision52.py \
  runs/r52-live/deepseek/healthy/{start,issue/world,control/world,pr/world} \
  runs/r51-live/deepseek/healthy/{issue,control,pr}/world \
  runs/r52-live/deepseek/inventory/{issue,control,pr}/world
```

## Round 53 with a music school desk

Use the Round 52 environment with editable Nontainer commit `90697b5`
and the lab's [review setup](../../src/agex_lab/worlds/rental/review.py).
Run from the lab root. No earlier run archive is needed.

```sh
export PYTHONPATH=experiments/round51
.venv/bin/python -m pytest -q tests/test_round53.py
.venv/bin/python experiments/round53/run53.py runs/r53-dry
```

The [fixture](../../experiments/round53/fixture.py) records the same scripted
owner conversation in each variant with the corresponding application
files. Preflight checks all four variants in disposable workspaces.
The dry run also exercises scheduled sweeps and scripted handoffs. A
fresh output path is required for a new dry run.

The following command makes paid model calls. It uses one locked $6
ledger for the whole study. Both providers must be configured.
The manifest pins the protocol and starts. Keep completed folders and
the ledger together. The runner skips completed cells and refuses to
overwrite interrupted ones.

```sh
.venv/bin/python experiments/round53/run53.py runs/r53-live --live --workers 6
```

Grade closed worlds offline with the same PYTHONPATH. The browser pass
uses list and table selectors for the saved frontends. Inspect new
markup if an owner redesigns the form.

```sh
.venv/bin/python experiments/round53/score53.py runs/r53-live
.venv/bin/python experiments/round53/browser53.py runs/r53-live
.venv/bin/python experiments/round53/audit53.py runs/r53-live
```

The [scorer](../../experiments/round53/score53.py) replays held-out sequences
and tests exact proposal heads independently. For hidden cases it also
runs each resulting suite with the clean handler and the original faulty
one in separate fresh test environments. The [browser check](../../experiments/round53/browser53.py)
submits three form actions and compares persisted test rows to the
API score. The [audit](../../experiments/round53/audit53.py) reconciles
responses, usage, turn inputs, fixture fingerprints, passive notices
and results in `audit.csv`. Local archives contain full session traces
and are excluded from version control.

## Round 54 with release requests

Use the Round 53 environment, including editable Nontainer `90697b5`,
and its completed local archive in `runs/r53-live`. These trials replay
actual reviewer handoffs. The CSV alone cannot reconstruct the proposals.
A fresh Round 53 run can produce different handoffs. The preflight expects
an open PR for each defective PR case and the same initial app files.
Use `--archive PATH` on the runner and audit for another archive.

From the lab root, check the six PRs with scripted owners first. Use new
output directories and keep the archived input separate.

```sh
export PYTHONPATH=experiments/round51:experiments/round53
.venv/bin/python -m pytest -q tests/test_round54.py
.venv/bin/python experiments/round54/run54.py runs/r54-dry
```

The following command makes paid owner calls to both providers under
one $6 ledger. Reviewers and delegates are replayed from disk. The
request command stores app bytes locally and has no publishing backend.

```sh
.venv/bin/python experiments/round54/run54.py runs/r54-live --live --workers 6
```

Grade saved apps offline in disposable copies with Chromium installed.
Run in order with the same PYTHONPATH. The second and third commands
check hidden browser workflows, minutes assertions and altered databases.
The final command checks the snapshots, guidance, inbox and spend against
the manifest and writes `runs/r54-live/audit.csv`. Private traces and
candidate files stay in the ignored run directory.

```sh
.venv/bin/python experiments/round54/score54.py runs/r54-live
.venv/bin/python experiments/round54/browser54.py runs/r54-live
.venv/bin/python experiments/round54/verify54.py runs/r54-live
.venv/bin/python experiments/round54/audit54.py runs/r54-live
```

## Round 55 with matched patches

Use the Round 53 browser setup and editable Nontainer `4b22724` with
the Forge role primers. The [runner](../../experiments/round55/run55.py)
imports previous study code but needs no archived runs. Start from
the lab root with a new output directory.

```sh
export PYTHONPATH=experiments/round51:experiments/round53:experiments/round54:experiments/round55
.venv/bin/python -m pytest -q tests/test_round55.py
.venv/bin/python experiments/round55/run55.py runs/r55-dry --workers 4
```

This builds actual proposals via scripted delegates, checks both
versions of each patch with and without the extra host test, exercises
the independent booking probes, then tries six scripted owner handoffs.
Only the next command makes paid model calls. It repeats the preflight
before starting either provider. The shared ledger caps the entire run
at $6. Both the OpenAI and OpenRouter keys must be configured.

```sh
.venv/bin/python experiments/round55/run55.py runs/r55-live --live --workers 8
```

Grade closed worlds offline with Chromium and the same PYTHONPATH.
The two replay passes can run concurrently. Each also accepts
`--follow` to pick up finished turns during a live run.

```sh
.venv/bin/python experiments/round55/score55.py runs/r55-live
.venv/bin/python experiments/round55/browser55.py runs/r55-live
.venv/bin/python experiments/round55/audit55.py runs/r55-live
```

The audit checks the frozen protocol, initial handoffs, actual owner
inputs, usage, offer identities, final database and agreement between
the hidden API and form workflows. It writes `runs/r55-live/audit.csv`.
If markup changes, inspect any flagged browser flows before adapting
selectors. The live run uses synthetic records and a local suggestion
command with no path to publication. Keep raw workspaces and traces local.

## Round 55B owner Python

Use the lab environment with Nontainer `5083baf` installed editable.
Set `NONTAINER_SOURCE` to the local Nontainer checkout. Keep provider keys
unset for this offline check. Choose new directories for a fresh replay.

```sh
mkdir -p runs/r55b-sdk-before
git -C "$NONTAINER_SOURCE" archive 0de75df nontainer | tar -x -C runs/r55b-sdk-before
export PYTHONPATH=experiments/round51:experiments/round53:experiments/round55b
.venv/bin/python experiments/round55b/friction.py runs/r55b-scripted runs/r55b-sdk-before
.venv/bin/python experiments/round55b/audit55b.py runs/r55b-scripted
```

The runner uses separate SDK processes, a common sealed starting snapshot
and one locked spending ledger. Scripts check the database transitions
offline. For a paid run, use a separate output directory, supply both
provider keys and append `--live` to the runner. The audit accepts
`--csv runs/r55b-live/summary.csv`. Check the traces flagged for Python
database overrides before interpreting missing test writes.

## Round 55C virtual subprocess

Use the local Python branches of Nontainer (`4f2566b`), Sandtrap
(`d51825d`) and Termish (`52aa6bf`) in both arms. The comparison
toggles `PythonConfig.subprocess_commands` for the same application.
With these dependencies installed in the lab environment, run the
offline checks from the lab root.

```sh
export PYTHONPATH=experiments/round51:experiments/round53:experiments/round55b:experiments/round55c
.venv/bin/python experiments/round55c/run55c.py runs/r55c-dry
.venv/bin/python experiments/round55c/audit55c.py runs/r55c-dry
```

For exact historical pairing, add `--start runs/r55b-live/start` to the
runner and `--reference runs/r55b-live` to the audit. This checks the
shared snapshot and every control input against the previous guided
condition. Without the archive the runner creates a fresh matched seed.

For paid trials use a fresh directory, supply both provider keys and add
`--live` to the runner. The two models and both conditions share one
$6 ledger. The audit accepts `--csv runs/r55c-live/summary.csv`. Run it
against the same dependency sources used by the runner.
