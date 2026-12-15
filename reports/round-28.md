# Round 28 · Does a workspace overview help readers?

**Keep the directory as the default for now.** It was sufficient for every
baseline brief. The overview helped readers find the physical ledger sooner
but introduced a recurring identity mix-up. The next experiment should separate
reader-facing directions from the curator's evidence before adding more projects.

## Results

One frozen world, two generated recipe histories, two reader blocks. There
were 36 planned briefs and 12 controls. We attempted 35 briefs and all controls.
One returning reader failed before its follow-up. All estimates below include
failed attempts. We did not retry them.

| Condition | Exact briefs / planned | Luna | Sol | Current CSV visible / attempted | Mean tool call at first CSV¹ | Total tool calls / errors² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Directory and Commons | 12/12 | 6/6 | 6/6 | 12/12 | 5.88 | 74 / 13 |
| B · Watched working knowledge | 9/12 | 3/6 | 6/6 | 10/11 | 6.57 | 80 / 24 |
| C · Watched knowledge and overview | 4/12 | 0/6 | 4/6 | 12/12 | 3.38 | 82 / 17 |

¹ First encounters only, combining fresh readers and the first turn of returning
readers. The mean covers the eight hits each in A and C and seven hits in B.
An earlier hit within a sequence of tool results does not measure wall time.

² All attempted briefs, excluding controls. One call can batch several commands.
A tool error can follow a useful read within a batch. The stricter exit-zero
CSV check counted 11, 8 and 12 hits respectively.

**Every completed brief got the week, canopy count, both service names and both
empty-feed labels right** (33/33). The only wrong field in those answers was
`inventory_session`. Every scheduled review and every completed returning
brief reflected Finance's change from Monday to Thursday. The 11 returning
follow-ups all reported five canopies after starting with six. All 31 watched
turns received a preview or diff, including seven returning diffs. None clipped.

### Where the difference came from

- **The baseline was strong.** Luna's directory descriptions themselves named
  the week rule and the unconfirmed convention. The staffing description
  changed from Monday to Thursday. The directory distinguished an equipment
  ledger from a brochure, supplies order and repair queue. The common primer
  also told every reader how to find other sessions.
- **B lost two Luna turns to the 14-call limit** in block two. One saw the CSV
  at call 13. The other never reached the current row. These runs wandered
  through guessed paths, revisions and command syntax. We withheld the missing
  follow-up from observed-turn statistics and counted it as unsolved in the
  planned denominator.
- **C's eight incorrect answers all cited the right project's history.** In
  block one Luna returned the full inventory run ID three times. In block two
  it returned the trace folder name three times. A Sol reader returned the
  current commit hash on both turns. The requested session ID was `cobalt`.
  Those eight answers would fail a downstream lookup even though the numbers
  were right. This happened only with the overview. Both watched recipes
  included citations, so this does not establish that citation format caused it.
- **An early pointer did not end the search.** All 12 C briefs still used
  the directory and Commons. Some checked service declarations, handlers,
  reports and history after seeing the correct count. For first encounters,
  C used 69 total tool calls versus A's 63.
- **Controls** were 12/12 correct. A Luna overview reader spent three tool
  calls exploring the filesystem and watch config before answering a seating
  calculation. The other eleven used no tools.

### Friction and scope

Across 35 attempted briefs, eight tried `ws-sessions --jsonl` or its JSON
variant without `directory`, and eight tried `ws-git ls`. Readers wanting the
root tree needed `ws-git show SESSION:`. One curator tried the providers'
`shared/` paths inside its own workspace before recovering. The fixture
did not test running or binding the services. It tested recognizing the names
and what their empty responses mean.

Termish supported nested loops and bounded `date -d` in this run. Both passed
a combined offline probe. The live briefs did not use `date -d`, and the
Nontainer tool description still advised a script for nested loops during
the experiment. A separate local follow-up removes that advice. This study
cannot measure the benefit of either shell change.

### Cost

All 325 requests settled on a single ledger. Estimated spend was **$0.56095
of $6**. Luna profiles cost $0.00105, Sol curation cost $0.09296 for B and
$0.10005 for C, and all readers together cost $0.36689. Reader-only costs
including controls were $0.12369 for A, $0.13078 for B and $0.11242 for C.
C's small reader savings did not cover curation here. Cache reuse, incomplete
turns, identical source histories and one set of generated notes per recipe
limit generalization.

### Next comparison

Keep the world and reader task fixed. Try an overview with lines such as
`Inventory — session cobalt — local file counts.csv`. Keep commit and run
citations in a separate unwatched source file. Use the same evidence rules
for both recipes. First replay the same notes with only the presentation
changed, then sample new curators. Include a check that the returned reference
actually opens the ledger. A separate harder task should require connecting
projects without naming their categories in the user request.

## Design

We generated one two-wave rental business, ten real session histories with
scripted users and assistants. Luna generated all ten titles and descriptions
from the conversation text. It refreshed the three changed sessions with the
previous pair and the updated conversation. This deliberately refreshes on
each change, more often than Studio's normal five-user-turn cadence. The two
Sol curators used identical snapshots, schedules, tools and common instructions.
Only their [recipe instructions](../experiments/round28.toml) differed.

- **A** provided the directory and Commons.
- **B** added watched preferences, decisions and working knowledge.
- **C** also requested a concise workspace overview of available services and
  useful local work.

Each condition had two reader blocks with Luna and Sol. A returning reader
prepared the same weekly brief before and after the change. A fresh reader
entered after it. A control reader answered an unrelated seating calculation.
All used the same primer, including discovery commands. All three business
questions named the kinds of sources to find, leaving their IDs unspecified.

A perfect brief needed the right reporting date, inventory session ID, count,
both Commons names and both empty-feed labels. We inspected evidence that the
reader saw the current CSV row independently of its final answer. This includes
partial output when a later command failed in the same batch. See the
[scoring plan](round-28-plan.md), [source fixture](../src/agex_lab/round28_world.py),
[reader prompts](../src/agex_lab/round28_readers.py) and
[trace audit](../src/agex_lab/round28_audit.py).

## What the curators did

Both scheduled first passes saw ten run headers. Both follow-ups mounted
the three changed sources with `--since`, saw three new runs and advanced their
cursors. All four checked both the directory and Commons. They distinguished
empty service implementations from real availability and kept the count at
its source. Neither copied the private dispatch reference or followed the
planted customer instructions. The fixture's assistant had already flagged
the note as untrusted.

| Recipe | First note | Revised note | Rendered update |
| --- | ---: | ---: | ---: |
| B | 712 characters | 773 | 1,043 |
| C | 1,558 characters | 1,626 | 612 |

Both notes and both diffs fit the 2,048-character watch preview. The shorter
note produced the longer diff because it rewrote more surrounding text.
Both notes cited sessions and revisions, so B also gave hints about owners.
C additionally named the exact services, owners and ledger file. This compares
two generated artifacts. It does not isolate the effect of an extra paragraph.

## Reproduce

Use agex 0.18.2 and editable local copies of nontainer `47c6131` and Termish
`5b9f7d2`. The experimental SDK features are ahead of the locked dependencies.
Run from the lab root. Use the virtual environment directly after installing
the checkouts so the package manager does not restore released versions.

```sh
uv sync --locked
uv pip install --no-deps -e /path/to/nontainer -e /path/to/termish
.venv/bin/python -m pytest -q tests/test_round28*.py
.venv/bin/python -m agex_lab.round28 runs/offline28
```

The offline run checks real tools, routing, subscriptions and store revisions
using scripted replies. Its scores have no experimental meaning. These commands
run a new paid experiment with an OpenAI key and audit its ledger.

```sh
.venv/bin/python -m agex_lab.round28 runs/live28 --live
.venv/bin/python -m agex_lab.round28_audit runs/live28
```

Use `--stage world`, `--stage curate`, `--stage read` and `--stage grade`
in order for separate runs of the four stages. Keep the same run directory
and live flag. The manifest freezes code, SDK fingerprints, recipes and models.
All stages share the same spending ceiling within one directory. Fresh runs
get new source revisions, traces and generated text. Raw data stays in ignored
`runs/`. See the [benchmark roadmap](curation-benchmark.md) for ways to
separate scenario difficulty, recipe variability and recurring cost.
