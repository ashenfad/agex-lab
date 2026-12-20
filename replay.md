# Offline checks for Rounds 24–60

Use Python 3.13 and uv from the lab root. These checks use synthetic data and
scripted providers. Leave model keys unset and unset `NONTAINER_KV` so the
fixtures use local storage. Skip sections labeled live unless you intend to
call paid providers. Keep stores, transcripts, ledgers and manifests under
ignored `runs/`. Only share reviewed aggregate results.

## Released packages

```sh
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY ANTHROPIC_API_KEY
uv sync --locked
.venv/bin/python -m pytest -q -rs
```

The lockfile pairs Nontainer 0.33.1 with agex 0.18.2. It includes the Commons
skill catalog, service bindings, disposable environments and Forge. Use the
locked environment for current checks, including the board and Forge
tests. The `-rs` flag explains skips. Some library studies use the old
`library_fs` or `Commons(managed=...)` interfaces, and Round 55C uses a
prototype of subprocess support. The Studio instruction checks need a
separate Studio installation.

To include the workplace browser check, run the following from the lab root.

```sh
uv sync --locked --extra browser
.venv/bin/python -m playwright install chromium
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_workplace_sdk.py
```

## Try a maintenance handoff

In [Round 60](reports/round-60.md) a reviewer sent a failing test to each of
three app owners. In the paired condition the reviewer also sent a patch.
After the setup above, run this from the lab root with a fresh output path.

```sh
PYTHONPATH=experiments/round51:experiments/round58:experiments/round59:experiments/round60 \
  .venv/bin/python experiments/round60/run60.py runs/handoff
```

The runner checks each example against the broken and repaired apps, then
delivers the six reports. Look in `runs/handoff/trials/sol/` for each
owner’s `issue` and `patch` results under repetition `0`. The `sol` label identifies
a scripted trial here. The owner acknowledges the notice, so this rehearsal
checks delivery and data integrity. See the [recorded study](reports/round-60.md)
for how live owners responded.

## Reading the round instructions

A rehearsal with today's packages tests compatibility. To reproduce an
original experiment, use the lab revision, SDK versions and input artifacts
recorded for that study. Keep historical editable installs in a separate
environment. Some studies depend on private run directories that are
excluded from Git.

## Round 34 with Commons

Use the locked environment for the current Commons variant.

```sh
.venv/bin/python -m pytest -q tests/test_round34.py
.venv/bin/python -m agex_lab.round34 runs/commons-first
.venv/bin/python -m agex_lab.round34 runs/commons-first --feedback
.venv/bin/python -m agex_lab.round34 runs/commons-second --repeat-of runs/commons-first
.venv/bin/python -m agex_lab.round34 runs/commons-second --feedback
```

The first two arms still use the overview and the one-sentence hint.
In C and D the handbook session offers a stock check under
`shared/stock-check/` with `ABOUT.md` and `SKILL.md`. The reader uses
`ws-commons ls` and `cat /commons/stock-check/SKILL.md`. Only D also gets
an untrusted description in user context. The scripted provider supplies
the answers. This checks delivery, grading and the two-block protocol.

The [recorded trials](reports/round-34.md) used standalone SharedSkills.
New manifests record `skill_surface=commons`. Keep both blocks on the
same recipe. To reproduce the historical protocol use lab commit
`60aee17` and the SDK revision in the report.

## Round 35 with Commons

Use the same locked SDK setup as Round 34. The [plan](reports/round-35-plan.md)
describes the two studies. These commands rehearse the whole protocol
using scripted answers and tool-free debriefs. Use a fresh run directory.

```sh
.venv/bin/python -m pytest -q tests/test_round35*.py
.venv/bin/python -m agex_lab.round35 runs/round35
.venv/bin/python -m agex_lab.round35 runs/round35 --feedback
.venv/bin/python -m agex_lab.round35_review runs/round35 runs/round35/summary.csv
```

The exporter checks that feedback receipts reconcile with the task ledger.
It writes summary.csv and summary-trials.csv. The latter includes the model
reply number when each piece of evidence first appeared. Zero indicates
delivery before the first call. An empty cell means the exact text was
never observed. Scripted call and token costs are zero.

For a paid run, use synthetic data, configure the two providers and pass
`--live` to both the trial and feedback commands. A fresh run directory
starts a new budget. A single trial covers both studies. The feedback
ledger carries the trial charges forward.

## Round 36 with pinned citations

Use Nontainer commit `2e4f256` for this trial. Install it in the locked
environment with `uv pip install --no-deps -e /path/to/nontainer`. Run
from the lab root with model keys unset. Keep older trials on the SDKs
recorded in their own reports because the terminal description changed.

```sh
.venv/bin/python -m pytest -q tests/test_round36.py
.venv/bin/python -m agex_lab.round36 runs/round36
.venv/bin/python -m agex_lab.round36 runs/round36 --feedback
.venv/bin/python -m agex_lab.round36_review runs/round36 runs/round36/summary.csv
```

The [plan](reports/round-36-plan.md) covers all 64 trials. Offline readers
use scripted answers and always open the later bulletin. The exporter checks
charges and file references and writes summary.csv and summary-trials.csv.
The source run IDs and hashes vary with each new seed. The full source
reference in memory is generated from the actual history before the later
bulletin. For a paid trial use a fresh directory and pass `--live` to both
the trial and feedback commands. The latter carries forward all task costs.

## Round 37 with longer conversations

Use the same Nontainer version and environment as Round 36. The new
[study](reports/round-37-plan.md) shares the supplier runner and grader.
Use lab commit `c52633b` if you need to continue a frozen Round 36 run
whose original hashes predate that change.

```sh
.venv/bin/python -m pytest -q tests/test_round36.py tests/test_round37.py
.venv/bin/python -m agex_lab.round37 runs/round37
.venv/bin/python -m agex_lab.round37 runs/round37 --feedback
.venv/bin/python -m agex_lab.round37_review runs/round37 runs/round37/summary.csv
```

The offline rehearsal builds 24-turn histories and supplies the expected
answers to scripted readers. It checks delivery, verification and grading.
For measured trials, use a fresh output directory with both providers
configured and explicitly pass `--live` to the trial and feedback commands.
Each run directory starts a new spending ledger. Keep the raw data local.

## Round 38 with the SDK Commons primer

Use the editable SDK from Round 37. The [study](reports/round-38-plan.md)
keeps the read-only lab role and adds the SDK view's full primer. Run the
Round 37 offline commands above first for identical paired source histories.

```sh
.venv/bin/python -m pytest -q tests/test_round38.py
.venv/bin/python -m agex_lab.round38 runs/round38 --sources-from runs/round37
.venv/bin/python -m agex_lab.round38 runs/round38 --feedback
.venv/bin/python -m agex_lab.round38_review runs/round38 runs/round38/summary.csv --compare runs/round37
```

The comparison checks identical sources, models, questions, terminal
descriptions, user messages and system text apart from the primer substitution.
It produces grouped scores, per-trial grades and a file of matched pairs.
For a standalone replay, omit both `--sources-from` and `--compare`.
Use commit `8cc22bc` to resume older Round 37 manifests with frozen code hashes.

For a live study use a fresh directory, configure the providers and pass
`--live` to both Round 38 trial and feedback commands. Use only trusted local
synthetic source stores. Match live trials to a live baseline. Every new run
directory has an independent budget.

## Round 39 with four address displays

Use the same editable SDK as Round 38. The [experiment](reports/round-39-plan.md)
changes two displays inside each reader process. No SDK checkout changes
are needed. Use the Round 37 rehearsal above to reuse exact source histories,
or omit `--sources-from runs/round37` for new synthetic sources.

```sh
.venv/bin/python -m pytest -q tests/test_round39.py
.venv/bin/python -m agex_lab.round39 runs/round39 --sources-from runs/round37
.venv/bin/python -m agex_lab.round39 runs/round39 --feedback
.venv/bin/python -m agex_lab.round39_review runs/round39 runs/round39/summary.csv
```

The scripted reader deliberately exercises both commands in every condition.
Use this rehearsal to check rendering and grading. Only the live readers
decide whether to look up the memory file. The exporter checks all quartets
and writes three CSVs with grouped results, individual grades and paired
comparisons. Lower and higher refer to the variant relative to the baseline.
For binary measures, lower means true became false.

Paid trials require a fresh run directory and `--live` on both the reader
and feedback commands. Use only synthetic source stores. Use lab commit
`e72b070` to continue a Round 38 run with its original protocol hashes.

## Round 40 with dated memory and a live index

Use Nontainer commit `23acc07` (or a compatible checkout with mounted
paths in `ws-commons ls`). Install it in editable mode as above. This
[study](reports/round-40-plan.md) builds four synthetic source stores
with the current SDK and shares them across all conditions. Each case
uses the SDK's own text listing and one of four memory files.

```sh
.venv/bin/python -m pytest -q tests/test_round39.py tests/test_round40.py
.venv/bin/python -m agex_lab.round40 runs/round40
.venv/bin/python -m agex_lab.round40 runs/round40 --feedback
.venv/bin/python -m agex_lab.round40_review runs/round40 runs/round40/summary.csv
```

The scripted reader opens the listing, historical pin, current index and
later bulletin in all conditions. Its scores validate the harness. The live
reader decides which records to open. The exporter checks matching inputs,
source references and receipts, then writes grouped scores, trial grades
and paired comparisons. For a paid run configure both providers, use a
fresh directory and add `--live` to both trial and feedback commands.

Use lab commit `a3f40e2` with Nontainer `2e4f256` to resume the original
Round 39 manifest. New Round 39 rehearsals normalize the first column
before applying either display so the new SDK cannot double the prefix.

## Round 41 with scheduled reviews

Use the same editable SDK as Round 40. See the [plan](reports/round-41-plan.md).
To continue an existing Round 40 run with the original protocol hashes, use
lab commit `f1f623f`. New reader runs can start on either side of a scheduled
review without overwriting the curator's file.

```sh
.venv/bin/python -m pytest -q tests/test_round41.py
.venv/bin/python -m agex_lab.round41 runs/round41
.venv/bin/python -m agex_lab.round41 runs/round41 --feedback
.venv/bin/python -m agex_lab.round41_review runs/round41 runs/round41/summary.csv
```

The first command after pytest builds four histories, schedules eight
independent reviews and runs 96 readers. The scripted reviewer has access
to the fixture answer to verify file delivery. Live reviewers receive
only the workspace, review instructions and pinned activity since the
saved cursor. For a live run use a fresh directory, configure OpenAI
and OpenRouter and pass `--live` to the review and feedback commands.
The exporter rechecks grades, pins and receipts and writes five CSVs.
All stores and transcripts stay inside the run directory.

## Round 42 with conditional notices

Use a completed Round 41 reader run from the same editable SDK. Its
reviewed stores contain both the pinned memory and the host's cursors.
The [study](reports/round-42-plan.md) copies those stores and runs
three reader conditions per source history.

```sh
.venv/bin/python -m pytest -q tests/test_round42.py
.venv/bin/python -m agex_lab.round42 runs/round42 --previous runs/round41
.venv/bin/python -m agex_lab.round42 runs/round42 --feedback
.venv/bin/python -m agex_lab.round42_review runs/round42 runs/round42/summary.csv
```

For live work, use a fresh directory and a live Round 41 source, configure
OpenAI and OpenRouter, and add `--live` to the reader and feedback commands.
The lab decorates watched contents locally before comparison. Stored memory
has the same text across all three conditions. The SDK stays unchanged.
The returning-reader test exercises a source-only change with scripted turns.

## Round 43 with explicit review status

Use the same SDK and the Round 42 snapshots above. See the
[plan](reports/round-43-plan.md) for the matched cases. The tests exercise
the returning-reader sequence with both the old and revised displays.
To continue a Round 42 run with its original code hashes, use lab commit
`19d32e8`.

```sh
.venv/bin/python -m pytest -q tests/test_round42.py tests/test_round43.py
.venv/bin/python -m agex_lab.round43 runs/round43 --previous runs/round42
.venv/bin/python -m agex_lab.round43 runs/round43 --feedback
.venv/bin/python -m agex_lab.round43_review runs/round43 runs/round43/summary.csv
```

For live runs, use a fresh directory and live Round 42 sources. Configure
OpenAI and OpenRouter and add `--live` to the reader and feedback commands.
Only the unchanged and decision-changing cases participate. The two groups
have separate comparisons and denominators.

## Historical editable packages

Start from the locked environment above. Point these variables at local Git
checkouts of Nontainer `a107501` and Termish `5b9f7d2`. The package versions
still say 0.29.0 and 0.7.0. Verify the commits and imported files.

```sh
N=/path/to/nontainer
T=/path/to/termish
git -C "$N" rev-parse HEAD
git -C "$T" rev-parse HEAD
uv pip install --no-deps -e "$N" -e "$T"
.venv/bin/python -c 'import nontainer, termish; print(nontainer.__file__, termish.__file__)'
.venv/bin/python -m pytest -q -rs tests/test_curator.py tests/test_round2*.py tests/test_round3[0-3]*.py
```

Expect no skips in this selection. Use the virtual environment's Python
directly because a project sync can restore the releases. Run
`uv sync --locked --reinstall-package nontainer --reinstall-package termish`
to restore them deliberately.

Round 33 used released agex 0.18.2 without the truncated-tool-call patch
in agex #136. Record any local patches and actual SDK commits with new runs.
The final experimental SDK includes recursive listings and quoting changes
made after measurement. Retain the original manifest fingerprints when
interpreting the [historical results](reports/round-33.md).

## Integrated SDK with stable shared reads

Repeat the editable setup with the integrated checkouts, including the
session directory and watch modes. Then run the additional test by path.

```sh
.venv/bin/python -m pytest -q -rs tests/stable_watch.py
```

Expect three passes and no skips. A scripted reader opens a cold mount, a
preloaded mount or a mount where a different owner now holds the alias.
The test compares the complete bytes returned by each fixed command with
the corresponding owner's file and reopens the reader to check that the
delivery stays quiet. Only `ws-watch read .memory:shared/memory/MEMORY.md`
must follow the original owner across all three cases. Never execute
commands copied from a notice or peer file.

The [Round 33 audit](src/agex_lab/round33_audit.py) still requires the
historical `cat /commons/memory/MEMORY.md` hint for clipped traces. Its
small scripted rehearsal can pass without clipping. The frozen Round 32
stores do produce clipped turns, so expect the historical audit to reject
those candidate traces. Keep candidate comparisons separate from the
historical scores.

## Round 44 with a persistent rental business

Use the editable SDK setup above. The original run used Nontainer
`6707231`, agex 0.18.2, Sandtrap 0.8.0 and Termish 0.8.0. Keep the same
SDK checkout for generation and review. Choose a fresh output directory.

```sh
.venv/bin/python -m pytest -q tests/test_round44.py
.venv/bin/python -m agex_lab.round44 runs/rental-control
.venv/bin/python -m agex_lab.round44_review runs/rental-control
```

The control runs five requests in each of two businesses. Each business
has separate staffing, inventory and dashboard conversations. The Commons
dashboard binds two live services. The shared dashboard imports the other
reports. Both should pass 48 checks, including the new payroll rule before
the dashboard session returns. Review rebuilds each checkpoint in a clean
store from the saved files, dispatches requests inside the sandbox and
writes `trials.csv`. It needs no provider credentials.

The paid study adds a second payroll variant, runs both layouts with each
model and shares one $6 ledger across the eight businesses. Use `--live`
only with a fresh directory and a new spending allowance. The ledger
applies to that invocation. A new directory starts a new budget. See
[the study notes](reports/round-44.md) for interpretation.

## Round 45 with independent applications

Use the editable environment described for Round 44. The scripted control
builds a small read-only page for each of three working read/write APIs.
The live owners build their entire applications. Both use a persistent
local kvgit store plus independent host databases. Use an empty run path.

```sh
.venv/bin/python -m pytest -q tests/test_round45.py
.venv/bin/python -m agex_lab.round45 runs/rental-history
.venv/bin/python -m agex_lab.round45_review runs/rental-history --browser
```

The browser probe requires Playwright and Chromium. Omit `--browser` for
only the HTTP and history checks. Expect seven checkpoints, 90 checks and
a successful rebuild of the final reports from empty databases. The
runner resumes a matching directory at the first unaccepted step. The
review never spends money. A new `--live` growth run uses two models
against one $6 ledger per directory. Retrying in that directory retains
the spending history, including unreported requests. An interrupted or
failed attempt stays in its own directory. After a completed application
fails a contract check, `agex_lab.round45_repair` can issue one paid
follow-up in its original session with the existing imports. Supply the
base directory, model, step, `--live` and `--prompt`. This preserves the
failed turn for separate scoring. For the saved Round 45 runs, use
`round45_review` to replay the recorded attempts with the corrected grader.

### Fork a saved business

Use a model directory such as `runs/r45-live/sol` or
`runs/rental-history/scripted`. The last step is `07`. Earlier steps
contain only the projects and user events that existed by then.
The helper below verifies the saved files, session heads and conversations,
then removes the disposable copy on exit.

```python
from pathlib import Path
from agex_lab.round45_review import branch
from agex_lab.native_workplace import http
from agex_lab.worlds.rental.scenario import OWNERS

with branch(Path("runs/rental-history/scripted/07")) as world:
    print(world.state["date"], world.state["directory"])
    with world.session(OWNERS["inventory"][0]) as (_, app, *_):
        print(http(app, "/api/totals?as_of=2027-04-05"))
```

For a persistent child, call `restore(source / "world", destination, digest)`
from `agex_lab.worlds.snapshots` with the checkpoint hash in
`source / "result.json"`. Use the returned state with
`RentalWorld(destination, state)`. After closing the store, call
`seal(destination, state)` to freeze the child. Keep original checkpoints
closed and copy them before opening SQLite. Only restore trusted local
fixtures. Hashes detect drift and do not establish the origin of a fixture.

The optional `round45_forms` script exercises the observed live UIs in
cloned test databases. It assumes the generated form controls and is
separate from the general benchmark. See [the study notes](reports/round-45.md).

## Round 46 with a fresh dashboard session

Use a local copy of each accepted Round 45 checkpoint `07` (including
`result.json` and `world/`). The study used Nontainer main at `8f5caf0`
and Sandtrap 0.9.0. Keep an editable SDK install in the lab environment
and use its Python directly. The [study](reports/round-46.md) includes
links to the prompts and results.

```sh
uv pip install --no-deps -e /path/to/nontainer sandtrap==0.9.0
.venv/bin/python -m pytest -q tests/test_round46.py
```

The tests run without providers. They exercise inbox delivery across
checkpoints and compare a hardcoded answer against a live integration.

### Live runs

These commands spend model budget. Each new base directory has its own
$6 limit. Keep the same base for both phases and the optional diagnostic.
Use the original live checkpoints, with the two model names as subfolders.
Both initial dashboard runs and follow-ups use fresh copies of sealed stores.

```sh
.venv/bin/python -m agex_lab.round46 runs/r46-live runs/r45-live first --live
.venv/bin/python -m agex_lab.round46 runs/r46-live runs/r45-live follow --live
```

Each pairing uses a new dashboard conversation. Only the projects it
contacts receive an inbox review turn, in staffing, inventory, bookings
order. The dashboard gets one follow-up if it contacted a source owner.
`--only BUILDER/INTEGRATOR` selects one pair. The default run uses all four.
Completed checkpoints are reused. Check the ledger and preserve partial
attempts before resuming an interrupted run.

For the separate DeepSeek output diagnostic, repeat both commands with
`agex_lab.round46_output` as the module name. These use the same ledger
and store the new attempts under `extended/`. The original diagnostic
stopped one session at the 40-call limit. To score such a first attempt
without resuming, use `round46_review` with the failed first-turn folder
and `--capped-parent runs/r45-live/BUILDER/07 --ui`. This only works
when there were no live writes and the history and source heads verify.
Both diagnostic sessions sent no notes, so they had no follow-up.

### Offline verification

Review each dashboard checkpoint on a disposable copy. The examples use
`find` to skip follow-ups that did not occur. Only use trusted fixtures.
The browser checks store rendered text and request diagnostics for manual
review. An operational page can display a source error, so check the
actual values before judging the UI.

```sh
find runs/r46-live -name result.json | grep -E '/(first|follow)/result.json$' |
while read -r path; do
    .venv/bin/python -m agex_lab.round46_review "${path%/result.json}" --ui
done
.venv/bin/python -m agex_lab.round46_summary runs/r46-live
# Additional checks specific to the saved dashboards and opsmetrics package
.venv/bin/python -m agex_lab.round46_recheck runs/r46-live
```

The summary writes `trials.csv`. The CLI checks the charge ledger, agent
identities, parent hashes, prompts, run IDs and frozen snapshots. Keep
private stores, session traces and unredacted tool results under `runs/`.

## Round 47 with a headless Commons board

Use the two Round 45 live checkpoints and the same Python environment as
[Round 46](#round-46-with-a-fresh-dashboard-session). The
[report](reports/round-47.md) compares passive notes with the same
instructions plus a shared discussion service. Sessions work in sequence
within each trial. The exercise assumes a single writer at a time.

### Offline fixture

`experiments/round47/` contains the reviewed board files from the Sol
build, including its test. The test loader removes the trailing `.txt`
from sandbox source and documentation. These checks exercise the board
through two real service bindings, reject invalid writes, verify that test
reads cannot see live posts and deliver one passive note from a scripted
agent. They require no model keys or saved live stores.

```sh
.venv/bin/python -m pytest -q tests/test_round47.py
```

### Live experiment

Use a new base for a new experiment. Keep the build and both conditions
under that same base so every paid call uses one locked $6 budget. The
first command asks Sol to generate a board. Inspect its handler, offered
routes and test results before the trial. A new build can differ from the
offline fixture. The second command verifies the board on scratch copies
and freezes the protocol, with no model calls.

```sh
.venv/bin/python -m agex_lab.round47_board runs/r47-live --live
.venv/bin/python -m agex_lab.round47 runs/r47-live runs/r45-live check
.venv/bin/python -m agex_lab.round47 runs/r47-live runs/r45-live all --live
```

Use `first` and then `follow` in place of `all` to separate the phases.
`--only board/sol/deepseek` selects one condition, source builder and
dashboard model. An incomplete attempt requires inspection before
resuming. A post alone never authorizes another turn.

### Offline grading

```sh
.venv/bin/python -m agex_lab.round47_review runs/r47-live runs/r45-live --audit
.venv/bin/python -m agex_lab.round47_review runs/r47-live runs/r45-live
```

The first command grades any unreviewed dashboard checkpoints in scratch
copies with the Round 46 probes, browser checks, authored tests and
source re-imports. The second verifies the ledger and checkpoint chain
and writes `trials.csv` under the run directory. Its rows exclude the
one-time build, which still counts toward spend. Review browser text,
actual board access and handoff content before interpreting results.

### Capped turns and additional checks

For the recorded study, three first turns hit the 40-call guard. After
inspecting their saved logs, seal the original attempts and issue the
normal follow-ups. Only use the following commands for those specific
incomplete checkpoints. The archive helper rejects existing results,
other failure types, changed inboxes and live writes outside the board.
It replays board appends in a disposable copy. Never resend the notes.

```sh
.venv/bin/python -m agex_lab.round47_capped runs/r47-live/prepared/sol runs/r47-live/board/sol/deepseek/first
.venv/bin/python -m agex_lab.round47_capped runs/r45-live/deepseek/07 runs/r47-live/notes/deepseek/deepseek/first
.venv/bin/python -m agex_lab.round47_capped runs/r47-live/prepared/deepseek runs/r47-live/board/deepseek/deepseek/first
.venv/bin/python -m agex_lab.round47 runs/r47-live runs/r45-live follow --live
```

The last command spends from the same ledger. Run offline grading
afterward. Two additional offline probes check undated reads in the
original and revised apps and the specific downstream service offered
by Sol on the DeepSeek-built business.

```sh
.venv/bin/python -m agex_lab.round47_review runs/r47-live runs/r45-live --undated
.venv/bin/python -m agex_lab.round47_review runs/r47-live runs/r45-live --downstream
```

## Round 48 with bounded handoffs

[Study notes](reports/round-48.md) · [Runner](src/agex_lab/round48.py) · [Grader](src/agex_lab/round48_review.py)

Use the same environment as Round 47. Scripted tests require no provider
keys or live checkpoints. They verify that stale notes and unapproved
senders cannot activate a recipient, two notes on one edge yield one turn,
and temporary provider changes propagate across two real bindings.

```sh
.venv/bin/python -m pytest -q tests/test_round48.py
```

### Live runs

Keep the two completed same-model `board/MODEL/MODEL/follow` snapshots from
Round 47. They contain working apps, conversation histories and an existing
board. Set the OpenAI and OpenRouter keys for the two live providers. Use a
new base for a new experiment. Both phases below spend from the same locked
$6 ledger. Do not point the second command at a new base.

```sh
.venv/bin/python -m agex_lab.round48 runs/r48-live runs/r47-live seed --live
.venv/bin/python -m agex_lab.round48 runs/r48-live runs/r47-live handoff --live
```

`all` runs both phases. The seed phase issues four inventory requests.
Each stock checkpoint forks into manual inbox review and bounded host
activation. Only new notes on the stock → booking → dashboard path can
advance the chain. A missing handoff ends that branch. The lab decides
after the sender finishes and coalesces each edge into one turn. Pending
receipts from Round 47 and board posts alone are ineligible. The runner
never resubmits a completed turn. Inspect any interrupted directory and
its charges before recovery. If a model reaches call 41, `at40.json` records
the changed file hashes, pending messages and database activity before it.

### Offline grading

```sh
.venv/bin/python -m agex_lab.round48_review runs/r48-live
.venv/bin/python -m agex_lab.round48_summary runs/r48-live runs/r47-live
```

Use the browser extra with Chromium. Grading works on disposable copies
of completed dashboard checkpoints. It exercises date changes, live edits,
old exports and downstream behavior after replacing each new service
response in turn. The summary validates delivery, parentage, opening
events and charges. Its `trials.csv` counts each common inventory turn
once. Check actual board traffic before interpreting the channel labels.

## Round 48B service and tool friction

[Study notes](reports/round-48b.md) · [Naming treatment](src/agex_lab/round48b.py)

Use the Round 48 setup, including its Round 47 parents. Install the
Nontainer checkout containing the service and ws-pytest changes with
`uv pip install --python .venv/bin/python --no-deps -e /path/to/nontainer -e .`.
Check the editable import before starting. The live trials used local
Nontainer commit `56173f1`. Keep the same checkout across both live commands.

The optional offline probes require the **original** Round 48 checkpoints.
They restore the two first versions of Sol's staging tests and try the
saved board from an unbound session. Every write goes to a disposable copy.

```sh
.venv/bin/python -m pytest -q tests/test_round48.py tests/test_round48b.py
.venv/bin/python -m agex_lab.round48b_probes runs/r48-live
```

Both paid commands use one new base and a single $6 ledger. The first
repeats Round 48. The second takes each completed DeepSeek turn back
to its immediate parent and changes the two advertised file-tool names.
The working files, histories and incoming handoffs all come from the
first run. No replay feeds another replay. The original spelling remains
in past conversation records, as it would after a tool upgrade.

```sh
.venv/bin/python -m agex_lab.round48 runs/r48b-live runs/r47-live all --live
.venv/bin/python -m agex_lab.round48b runs/r48b-live runs/r47-live --live
```

Grade both sets of dashboards offline, then reconcile all turns and
charges together. The summary verifies the parent, incoming note,
history, task and system text for each replay. Use the `naming` column
to separate the complete chains from the independent replays.

```sh
.venv/bin/python -m agex_lab.round48_review runs/r48b-live
.venv/bin/python -m agex_lab.round48_review runs/r48b-live/renamed
.venv/bin/python -m agex_lab.round48_summary runs/r48b-live runs/r47-live
```

## Round 49 with one acceptance brief

[Study notes](reports/round-49.md) · [Runner and brief](src/agex_lab/round49.py) · [Paired summary](src/agex_lab/round49_summary.py)

Use the Round 48B environment with the final Nontainer checkout
`dfc6b13`. The offline tests construct a fresh board with the Round 47
fixture. They need no provider keys or private checkpoints.

```sh
.venv/bin/python -m pytest -q tests/test_round49.py
```

For live work use the original Round 48 stores. The two required parents
are `runs/r48-live/deepseek/board/{manual,wake}/book`, each including its
sealed `world/` and `result.json`. The Round 48B handoffs already carry
the missing requirement and would answer a different question.

One paid command runs four pairs under one locked $6 ledger. Each pair
uses the same participant history, task, messages and booking checkpoint.
The lab posts the stock owner's simulated follow-up through the actual
board API on disposable brief branches only. The unchanged prompt tells
all readers to consult the board. No receipt, mention or notification
is added. The original arm goes first for Sol manual and DeepSeek wake.
The order is reversed for the other two pairs.

```sh
.venv/bin/python -m agex_lab.round49 runs/r49-live runs/r48-live --live
```

The grader and summary are offline. Install the browser extra and
Chromium. Reuse the same output directory and original parents.

```sh
.venv/bin/python -m agex_lab.round48_review runs/r49-live
.venv/bin/python -m agex_lab.round49_summary runs/r49-live runs/r48-live
```

The summary writes `trials.csv`. A blank `brief_result` means no tool
result contained the opening of the brief. `first_file_tool` identifies the first
file tool invocation and excludes shell and Python writes. Both are model-call
indices. The `responsive_keys` column lists keys matching all six staging
lists and both substituted provider responses. Only the requested
`stage` key counts toward the API requirement.

For new `app/api/staging.py` handlers a supplemental check records the
`side_route` response key (or `<list>` for a plain array) when the route
follows the booking service from `["bk1"]` to `["bk4"]`. It runs on a
disposable branch and does not affect the original grader.

## Round 50 with a busy board

[Study notes](reports/round-50.md) · [Runner](src/agex_lab/round50.py) · [Delivery checks](src/agex_lab/round50_summary.py)

Use the same environment, offline tests and original Round 48 parents as
[Round 49](#round-49-with-one-acceptance-brief). The first command makes
paid calls with a shared $6 limit. Use a new output directory. The two
grading commands use local snapshots and Chromium.

```sh
.venv/bin/python -m agex_lab.round50 runs/r50-live runs/r48-live --live
.venv/bin/python -m agex_lab.round48_review runs/r50-live
.venv/bin/python -m agex_lab.round50_summary runs/r50-live runs/r48-live
```

Each pair gets the same brief once, either as a passive inbox event
or a reply in the existing thread. The lab adds 12 unrelated exchanges
afterward. The inbox arm goes first for Sol manual and DeepSeek wake.
The summary checks the entire rendered turn opening and verifies
the board contents against the parent and the recorded writes.
`board_brief_complete` requires every sentence in one tool result.
`noise_messages` counts distinct unrelated messages in tool results.
Neither metric establishes what the reader paid attention to.

The original run encountered a 429 in Sol's first wake turn.
[The one-time recovery](src/agex_lab/round50_resume.py) applies only
to that interruption. It archives the failed turn, keeps the same
ledger and spaces calls to the two wake trials at least eight seconds
apart within each turn. For those calls it uses twice the measured
starting input tokens plus 20,000 for overhead and one token per
additional byte, capped by the original full byte estimate, plus the
maximum output allowance. The summary checks the retry input against
the archived input. Only completed trials contribute to the table.
The ledger retains the charges and outstanding hold for the interruption.

## Round 51 with an overnight reviewer

[Design and fixture rationale](experiments/round51/README.md) · [Findings](reports/round-51.md) · [Per-trial results](reports/round-51-trials.csv)

Use the editable Nontainer Forge branch at `7c5f5d6`, agex 0.18.2 and
the app/browser dependencies. The local run used Python 3.13, Sandtrap
0.9.0, Termish 0.8.0 and kvgit 0.5.3. Start from the original sealed
Round 45 stores under `runs/r45-live/{sol,deepseek}/07/world`. The
[fixture digests](experiments/round51/preflight.py) identify the exact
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
[runner](experiments/round51/run.py) verifies owner heads, database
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

[Findings](reports/round-52.md) · [Trial data](reports/round-52-trials.csv) · [Integration](experiments/round52/run52.py)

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

The [audit](experiments/round52/audit52.py) writes `runs/r52-live/audit.csv`.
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
and the lab's [review setup](src/agex_lab/worlds/rental/review.py).
Run from the lab root. No earlier run archive is needed.

```sh
export PYTHONPATH=experiments/round51
.venv/bin/python -m pytest -q tests/test_round53.py
.venv/bin/python experiments/round53/run53.py runs/r53-dry
```

The [fixture](experiments/round53/fixture.py) records the same scripted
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

The [scorer](experiments/round53/score53.py) replays held-out sequences
and tests exact proposal heads independently. For hidden cases it also
runs each resulting suite with the clean handler and the original faulty
one in separate fresh test environments. The [browser check](experiments/round53/browser53.py)
submits three form actions and compares persisted test rows to the
API score. The [audit](experiments/round53/audit53.py) reconciles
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
the Forge role primers. The [runner](experiments/round55/run55.py)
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
Nontainer branch at dfc6b13 as in Round 52. The two Round 55C tests skip
on the merged subprocess interface and run on the original stack above.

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
