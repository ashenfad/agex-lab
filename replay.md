# Running agex-lab

[Lab home](README.md) · [Findings](reports/recipe-evidence.md) · [All studies](reports/README.md) · [Methods](docs/methodology.md)

Use the **locked environment** to check the software or try a scripted
scenario today. For a particular published result, start with the
[original study protocols](#original-study-protocols). They record the
software and inputs the researchers used at the time.

## Released packages

Run from the repository root on macOS or Linux with [uv](https://docs.astral.sh/uv/).
The project selects Python 3.13. CI also runs the base suite on 3.12.
The lockfile pairs Nontainer 0.33.1 with agex 0.18.2.

```sh
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY ANTHROPIC_API_KEY
uv sync --locked
```

The examples below use synthetic data, scripted responses and local
storage. The initial install downloads dependencies. You can work
through the examples without a provider account.

## Choose an offline check

Run one command from the table after setup. Each uses fresh temporary
workspaces. The [README example](README.md#try-an-overnight-handoff)
also saves the handoffs to disk for inspection.

| Check | Command | What it exercises |
| --- | --- | --- |
| [Memory curator](reports/curator.md) | `.venv/bin/python -m pytest -q tests/test_curator.py` | Updates, subscriptions and checkpoints |
| [Peer skills](reports/round-34.md) | `.venv/bin/python -m pytest -q tests/test_round34.py` | Sharing a stock procedure through Commons |
| [Shared project](reports/round-44.md) | `.venv/bin/python -m pytest -q tests/test_round44.py` | Two layouts for the same rental business |
| [Board and notes](reports/round-50.md) | `.venv/bin/python -m pytest -q tests/test_round49.py` | Direct delivery and messages through a shared application |
| [Issue or patch](reports/round-60.md) | `.venv/bin/python -m pytest -q tests/test_round60.py` | Paired reports, matching inputs and passive delivery |

For the full base suite, run `.venv/bin/python -m pytest -q -rs`.
The skip report identifies historical library interfaces, the Round 55C
subprocess prototype, separate Studio installations and the browser extra.
The board and Forge checks now run together on the locked SDK.

To include the workplace browser test, install Chromium and the browser extra.

```sh
uv sync --locked --extra browser
.venv/bin/python -m playwright install chromium
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_workplace_sdk.py
```

To run a task on an agex-studio Hub in place of Nontainer, follow the
[Hub setup](docs/replay/hub.md). Its tests are skipped until then.

## Inspect the handoffs

After running the [README example](README.md#try-an-overnight-handoff),
inspect the results from the same directory.

```sh
.venv/bin/python - <<'PY'
import json
from pathlib import Path

root = Path("runs/handoff")
for probe in sorted(root.glob("*-probe.json")):
    result = json.loads(probe.read_text())
    print(probe.stem, result["before"]["pass"], "->", result["after"]["pass"])
for path in sorted(root.glob("trials/sol/*/0/*/result.json")):
    result = json.loads(path.read_text())
    item, = result["before"]
    print(item["kind"], item["title"], "data intact:", result["intact"])
PY
```

Expect three `False -> True` lines, one per corrected reference app.
Each title should appear twice, once as an issue and once as a PR, with
`data intact: True`. Open `runs/handoff/reservations-probe.json` for
the failing assertion and the passing test log.

The `sol` directory is a label for a scripted trial here. The owner
acknowledges the report. The reference repair runs on a separate copy.
For the live owners' actual repairs and costs, [check the recorded
results](docs/methodology.md#check-a-result-without-rerunning-a-model).
Use a fresh output path to repeat the example. The runner can resume
completed trials in an existing directory.

## Original study protocols

The [round index](reports/README.md#all-rounds) links each question to
its report. These guides preserve the commands used at different points
in development. Run them from the repo root, even when reading a guide
inside `docs/`.

| Rounds | Guide | What you may need |
| --- | --- | --- |
| 1–5 | [SkillEvolBench and early discovery](reports/early-studies.md) | Docker or Dud for the external grader. The `lab` CLI covers the pilot and early comparisons. |
| 6–23 | [Individual reports](reports/README.md#all-rounds) · [Commons replay notes](reports/commons-consolidation.md) | Earlier library APIs, Studio or recorded inputs depending on the study |
| 24–33 | [Directory and watch setup](docs/replay/memory.md#historical-editable-packages) · [Curator](reports/curator.md) | The linked reports specify original revisions and predecessor runs. |
| 34–43 | [Memory and discovery](docs/replay/memory.md) | Current Commons rehearsals for 34–35, historical SDKs and matched histories for later comparisons |
| 44–50 | [Connecting applications](docs/replay/integration.md) | Browser checks and, for some studies, saved Round 45 projects |
| 51–55C | [Review and repair proposals](docs/replay/review.md) | Original project snapshots for 51–52, then music school fixtures and prototype interfaces |
| 56A–60 | [Maintenance across days](docs/replay/maintenance.md) | Earlier checkpoints for follow-ups, Chromium for browser grading |

### Before running a historical study

- **Choose a revision.** Keep historical SDKs and the matching lab revision
  in a separate checkout and environment. Running `uv sync` can replace
  an editable install. A new run with newer software is a compatibility
  check. Preserve the original report and manifest.
- **Check the inputs.** Some protocols refer to private snapshots that
  aren't in Git. A regenerated business can have different commit IDs.
  A CSV supports analysis of the published rows even when the original
  snapshot is unavailable.
- **Control spending.** Read the entire stage before setting credentials.
  Live commands can send tasks, files and prior output to model providers.
  Some studies share a spending limit across stages. A fresh run directory
  may start a new allowance. Use only synthetic inputs.
- **Keep run data local.** Use ignored `runs/` for stores, transcripts and
  ledgers, and `.data/` for upstream fixtures. Run generated submissions in
  the experiment's isolated grader. Review any exported results before
  committing them.
