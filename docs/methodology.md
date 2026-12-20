# How we compare recipes

[Lab home](../README.md) · [Findings](../reports/recipe-evidence.md) · [Run a study](../replay.md)

We want to know when a way of working helps a second session finish a job.
A tool call can explain *how* someone did it. The result is what happened
to the records, the application or the next person's work.

## A worked comparison

In [Round 60](../reports/round-60.md), a rental company has three applications
with existing records, tests and conversation histories. Each has one known
defect. An owner returns to do unrelated work, such as renaming a heading.

1. **Hold the starting point fixed.** Save a [sealed copy](../src/agex_lab/worlds/snapshots.py)
   of the projects and their databases. Start each attempt from a new copy.
   The [runner](../experiments/round60/run60.py) checks that preparing the
   report leaves the owners' original revisions unchanged.
2. **Vary the handoff.** In both conditions the reviewer supplies the
   [same report and failing test](../experiments/round60/findings.py). In
   one condition a delegate also prepares a patch. The owner gets one
   passive notice when they return. The study covers three apps, two
   models and two repetitions, giving 12 pairs. Order alternates within
   the design.
3. **Grade saved work.** The [grader](../experiments/round60/grade60.py)
   reuses the [portfolio checks](../experiments/round59/score59.py).
   It tests the unrelated request, existing behavior and the repair on
   fresh copies. Restoring the original faulty handler lets us check
   whether the owner's new tests would detect the regression.
4. **Count the whole handoff.** The [audit](../experiments/round60/audit60.py)
   checks the paired inputs and attributes delegate calls to the patch
   condition. Discovery of the defect is scripted and outside both cost
   totals. The comparison measures what to send once a reviewer knows
   about a bug.

## Check a result without rerunning a model

The [published rows](../reports/round-60-turns.csv) are enough to compare
repair counts and effort. Run this from the repository root after setup.

```sh
.venv/bin/python - <<'PY'
import csv
from pathlib import Path

with Path("reports/round-60-turns.csv").open() as stream:
    rows = list(csv.DictReader(stream))
for arm in ("issue", "patch"):
    group = [r for r in rows if r["arm"] == arm]
    protected = sum(r["fixed"] == r["protected"] == "1" for r in group)
    calls = sum(int(r["total_calls"]) for r in group)
    cost = sum(float(r["total_usd"]) for r in group)
    print(f"{arm}: {protected}/{len(group)} fixed and protected, {calls} calls, ${cost:.4f}")
PY
```

Expected output, with estimated costs in USD

```text
issue: 12/12 fixed and protected, 104 calls, $0.2452
patch: 12/12 fixed and protected, 261 calls, $0.4606
```

That is 12 pairs around **three distinct defects**. A complex or poorly
specified repair could produce a different result. An owner might also
value a patch prepared in the background even if it increases total
calls. Calls measure effort imperfectly and do not measure user wait time.

## Reading other studies

- **Check the unit.** A reader, an owner turn and an entire business over
  four days answer different questions. In [Round 59](../reports/round-59.md)
  daily rows are cumulative. Summing them would count the same work repeatedly.
- **Check the control.** [Round 44](../reports/round-44.md) scores the period
  before the owner returns as well as the final dashboard. Looking only
  at the end would hide the difference between sharing files and pinning
  dependencies.
- **Check what was measured.** A scripted rehearsal tests delivery, setup
  and grading. Published live trials measure model behavior. Aggregated
  CSVs let readers recompute reported comparisons. They cannot recreate
  private snapshots or transcripts.
- **Check the environment.** The harness, tools, model mix and prices
  changed over time. Compare conditions within a study. Consult the
  [protocols](../replay.md#original-study-protocols) before comparing rounds.

## Keeping new comparisons matched

Use [`with_commons`](../src/agex_lab/primers.py) to include the active
Commons instructions once. Keep the task separate and inspect the rendered
system message. Use `override=` for an explicit instructional comparison
or historical replay, as in [Round 38](../reports/round-38.md).

For maintenance studies, [`owner_primer` and `reviewer_primer`](../src/agex_lab/worlds/rental/maintenance.py)
start with Forge's role instructions. Keep the project brief, tool grants
and publication policy in the study. Pass `override=""` to keep the tools
without the role instruction. Mount the Forge skill once. The
[primer checks](../tests/test_recipe_primers.py) cover the rendered skill
catalog and the original owner conditions. The current maintainer guidance
asks for a counterexample. Rounds 54 and 55 keep their original prompts.
