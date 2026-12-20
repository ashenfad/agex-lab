# Connecting independent applications

[Current setup](../../replay.md) · [Reports](../../reports/README.md) · [Methods](../methodology.md)

The rental business begins with a shared project comparison. Round 45
then produces the stores for later dashboard and board studies. If you
don't have those stores, use the [current offline checks](../../replay.md#choose-an-offline-check)
for the shared project and board fixtures.

Run commands from the repository root. Keep historical SDK installations
separate from the current lockfile. Leave provider keys unset for offline
checks. Live trials can incur charges.

- [Round 44 with a persistent rental business](#round-44-with-a-persistent-rental-business)
- [Round 45 with independent applications](#round-45-with-independent-applications)
- [Round 46 with a fresh dashboard session](#round-46-with-a-fresh-dashboard-session)
- [Round 47 with a headless Commons board](#round-47-with-a-headless-commons-board)
- [Round 48 with bounded handoffs](#round-48-with-bounded-handoffs)
- [Round 48B service and tool friction](#round-48b-service-and-tool-friction)
- [Round 49 with one acceptance brief](#round-49-with-one-acceptance-brief)
- [Round 50 with a busy board](#round-50-with-a-busy-board)

## Round 44 with a persistent rental business

Use a separate editable environment. The original run used Nontainer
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
[the study notes](../../reports/round-44.md) for interpretation.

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
separate from the general benchmark. See [the study notes](../../reports/round-45.md).

## Round 46 with a fresh dashboard session

Use a local copy of each accepted Round 45 checkpoint `07` (including
`result.json` and `world/`). The study used Nontainer main at `8f5caf0`
and Sandtrap 0.9.0. Keep an editable SDK install in the lab environment
and use its Python directly. The [study](../../reports/round-46.md) includes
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
[report](../../reports/round-47.md) compares passive notes with the same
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

[Study notes](../../reports/round-48.md) · [Runner](../../src/agex_lab/round48.py) · [Grader](../../src/agex_lab/round48_review.py)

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

[Study notes](../../reports/round-48b.md) · [Naming treatment](../../src/agex_lab/round48b.py)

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

[Study notes](../../reports/round-49.md) · [Runner and brief](../../src/agex_lab/round49.py) · [Paired summary](../../src/agex_lab/round49_summary.py)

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

[Study notes](../../reports/round-50.md) · [Runner](../../src/agex_lab/round50.py) · [Delivery checks](../../src/agex_lab/round50_summary.py)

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
[The one-time recovery](../../src/agex_lab/round50_resume.py) applies only
to that interruption. It archives the failed turn, keeps the same
ledger and spaces calls to the two wake trials at least eight seconds
apart within each turn. For those calls it uses twice the measured
starting input tokens plus 20,000 for overhead and one token per
additional byte, capped by the original full byte estimate, plus the
maximum output allowance. The summary checks the retry input against
the archived input. Only completed trials contribute to the table.
The ledger retains the charges and outstanding hold for the interruption.
