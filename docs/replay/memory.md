# Memory, watches and discovery

[Current setup](../../replay.md) · [Reports](../../reports/README.md) · [Methods](../methodology.md)

The first two sections describe the current Commons rehearsals. The original
Round 34 used SharedSkills. For the original runs, check each study's
revision and input requirements. The last two sections document the
older directory and watch setup used around Rounds 24–33.

Run commands from the repository root. Keep historical SDK installations
separate from the current lockfile. Leave provider keys unset for offline
checks. Live trials can incur charges.

- [Round 34 with Commons](#round-34-with-commons)
- [Round 35 with Commons](#round-35-with-commons)
- [Round 36 with pinned citations](#round-36-with-pinned-citations)
- [Round 37 with longer conversations](#round-37-with-longer-conversations)
- [Round 38 with the SDK Commons primer](#round-38-with-the-sdk-commons-primer)
- [Round 39 with four address displays](#round-39-with-four-address-displays)
- [Round 40 with dated memory and a live index](#round-40-with-dated-memory-and-a-live-index)
- [Round 41 with scheduled reviews](#round-41-with-scheduled-reviews)
- [Round 42 with conditional notices](#round-42-with-conditional-notices)
- [Round 43 with explicit review status](#round-43-with-explicit-review-status)
- [Historical editable packages](#historical-editable-packages)
- [Integrated SDK with stable shared reads](#integrated-sdk-with-stable-shared-reads)

## Round 34 with Commons

Use the [locked environment](../../replay.md#released-packages) for the current Commons variant.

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

The [recorded trials](../../reports/round-34.md) used standalone SharedSkills.
New manifests record `skill_surface=commons`. Keep both blocks on the
same recipe. To reproduce the historical protocol use lab commit
`60aee17` and the SDK revision in the report.

## Round 35 with Commons

Use the same locked SDK setup as Round 34. The [plan](../../reports/round-35-plan.md)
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

The [plan](../../reports/round-36-plan.md) covers all 64 trials. Offline readers
use scripted answers and always open the later bulletin. The exporter checks
charges and file references and writes summary.csv and summary-trials.csv.
The source run IDs and hashes vary with each new seed. The full source
reference in memory is generated from the actual history before the later
bulletin. For a paid trial use a fresh directory and pass `--live` to both
the trial and feedback commands. The latter carries forward all task costs.

## Round 37 with longer conversations

Use the same Nontainer version and environment as Round 36. The new
[study](../../reports/round-37-plan.md) shares the supplier runner and grader.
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

Use the editable SDK from Round 37. The [study](../../reports/round-38-plan.md)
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

Use the same editable SDK as Round 38. The [experiment](../../reports/round-39-plan.md)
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
[study](../../reports/round-40-plan.md) builds four synthetic source stores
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

Use the same editable SDK as Round 40. See the [plan](../../reports/round-41-plan.md).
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
The [study](../../reports/round-42-plan.md) copies those stores and runs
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
[plan](../../reports/round-43-plan.md) for the matched cases. The tests exercise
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

Start from the lockfile for the historical lab revision. Point these variables at local Git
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
interpreting the [historical results](../../reports/round-33.md).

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

The [Round 33 audit](../../src/agex_lab/round33_audit.py) still requires the
historical `cat /commons/memory/MEMORY.md` hint for clipped traces. Its
small scripted rehearsal can pass without clipping. The frozen Round 32
stores do produce clipped turns, so expect the historical audit to reject
those candidate traces. Keep candidate comparisons separate from the
historical scores.
