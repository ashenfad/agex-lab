# agex-lab

Can a fresh agent do better if it can find related work in other sessions? This Python lab compares four ways to expose the same prior work. It runs [agex](https://github.com/ashenfad/agex) in [nontainer](https://github.com/ashenfad/nontainer) workspaces and scores saved submissions with [SkillEvolBench](https://github.com/AIoT-MLSys-Lab/SkillEvolBench) graders.

The [first pilot](reports/discovery-pilot.md) compares Luna and Haiku on pagination and meeting scheduling for about $0.17 in estimated model costs.

## Round 11 · Python runtime and testing

The [runtime comparison](reports/runtime-ergonomics.md) repeats Round 10 on all four models with testing guidance, then with local shell and Python changes. Replaying saved apps and tests isolates the effect of changing the runtime on the same code. A [Luna and Haiku follow-up](reports/runtime-ergonomics.md#follow-up--making-tests-optional) tests optional unit testing advice and documents a delayed write after a failed script.

## Round 10 · Teaching library reuse

The [primer comparison](reports/reuse-primer.md) tests three ways to introduce the commons to Luna, Haiku, Sonnet and Sol. It measures useful dependencies, behavior when a library disagrees with the task, and unnecessary searches on a one-line task.

## Round 9 · Choosing a source and reusing a library

The [source and reuse study](reports/source-and-reuse.md) asks which calendar a returning planner trusts when two listings disagree, and whether more complex calendar and game tasks prompt agents to adopt existing libraries.

## Round 8 · An evolving ecosystem

The [Cedar study](reports/evolving-ecosystem.md) follows two sets of agents as they build overlapping apps, curate a directory and return after a calendar policy changes. It measures voluntary reuse and tests whether change notices help a returning agent apply revised rules.

## Round 7 · Shell and Python ergonomics

The [matched comparison](reports/ergonomics.md) measures friction across four models with local editable builds of Termish, Sandtrap and nontainer. It includes an offline report and instructions for repeating the live trials.

## Round 6 · Local SDK integration

The [integration report](reports/commons-integration.md) covers the local editable install, offline replay and matched discovery and vendoring tasks. It includes commands for repeating the study without replacing the original environment.

## Round 5 · Discovery and vendoring

The [discovery and vendoring study](reports/commons-discovery.md) compares self-identifying descriptions, a generated index and `ws-commons`. It also compares hand copying with a lab-only `ws-lib` command over two versions of three Python packages.

Use the completed Round 4 filesystem trials as the first directory and a separate output directory as the second. Keep the same locked dependencies. The three live stages use Luna and Haiku, require `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`, and can send synthetic workspaces and prior model output to those providers. They share Round 4's spending rules with a fresh ledger. The update stage requires the install runs.

```sh
uv run python -m agex_lab.discovery runs/round4 runs/round5 find --workers 4
uv run python -m agex_lab.discovery runs/round4 runs/round5 install --workers 4
uv run python -m agex_lab.discovery runs/round4 runs/round5 update --workers 4
uv run python -m agex_lab.discovery runs/round4 runs/round5 report
```

Only the last command runs offline. It verifies the saved baseline, regrades complete matched discovery sets, runs the saved consumer scripts in disposable nontainer sandboxes and writes `results.jsonl` to the new directory. The `commons` rows are historical. Exclude them when computing new spending. Keep run artifacts local.

## Round 4 · The commons

The [commons study](reports/commons.md) asks what agents choose to share, how they find useful work and whether they run it. It uses synthetic inputs, local nontainer workspaces, GPT-6 Luna and Claude Haiku 5.5. No benchmark download or VM is needed. Set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` before live runs. All commands below except `report` and `uv sync` can send synthetic task data and prior agent work to the providers and incur charges.

```sh
uv sync --locked
uv run python -m agex_lab.commons runs/round4 produce --workers 2
uv run python -m agex_lab.commons runs/round4 find --workers 4
# Only if the producers created no listings
uv run python -m agex_lab.commons_review runs/round4 --workers 4
uv run python -m agex_lab.commons runs/round4 reuse --workers 4
# Optional matched follow-up teaching how to use a script or module
uv run python -m agex_lab.commons_tip runs/round4 --workers 4
uv run python -m agex_lab.commons runs/round4 report
```

Keep the same output directory across stages. Use a new directory for an independent run. The shared ledger stops starting requests when settled estimated spend reaches USD 1. In-flight calls may still finish. The separate USD 4.80 reservation ceiling allows up to four concurrent worst-case context holds. Missing usage leaves the reservation outstanding. The live stages skip completed trials and reject changed protocols or producer snapshots.

The offline report regrades saved outputs and writes `results.jsonl`. Its directory, filesystem, grep and truncation columns count trials. The filesystem count includes byte reads during scans. Inspect the per-turn `trace.json`, `events.json` when present, and `tree.tar` to check actual use. The generated workspaces and conversations stay under the ignored `runs/` directory.

## Round 3 · Returning to a changed workspace

The [returning-session study](reports/returning-sessions.md) asks whether a short update helps agents use resources that appeared while they were away. Everything runs in agex-lab with synthetic data. No benchmark download, VM, inbox daemon or SDK changes are needed.

With [uv](https://docs.astral.sh/uv/), `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` configured, run the following from the repository root. Both `returning` commands can spend money. They share a single ledger in the specified directory.

```sh
uv sync --locked
uv run lab returning runs/round3 --workers 3 --setup-only
cat runs/round3/publication.json
uv run lab returning runs/round3 --workers 3
uv run lab returning-report runs/round3
```

1. Each model starts three projects. The lab retains the full first conversation and files for each project. A failed setup check stops the experiment.
2. The simulated environment gains three services, three relevant libraries and two distractions. A separate author sees only the directory metadata from before and after the change. It writes one changelog and one overview, frozen across every returning model and task. The author defaults to the first model (Luna).
3. Restore one project's conversation and files in a fresh store per follow-up. Compare silence, generic awareness, a changelog pointer, the digest itself and an updated overview. All arms can access the same resources, including both documents. Only a short block of context at the start of the ordinary turn varies. No separate wake or message is sent.

The full run has six opening turns, one authoring turn and 120 follow-ups. For a single-provider run add `--models haiku` or `--models luna` to both invocations. Keep model selection, budget and author fixed within a run. The default limit is USD 4.40 per directory across both models and all phases. The limit uses the same conservative reservation rules as Round 2. Use a new directory to change the protocol. Repeating a command skips graded work. Skipping `--setup-only` runs all phases in sequence.

`returning-report` is model-free. It writes `results.jsonl` with a row per follow-up, including parent run ID, grade, actions, usage, service calls, prior file reads, changelog attempts and successful reads. A successful read records access, not proof of reuse. The frozen notices live in `publication.json`. Inspect `request.json`, `events.json`, `trace.json` and the saved tree in each trial folder for more detail. Keep these files local.

### Mounted changelog follow-up

The [mounted pointer comparison](reports/mounted-pointer.md) replays just the 24 pointer tasks from a completed two-model Round 3 study. The notice points to a read-only file at `subscriptions/curator/changelog.md`. Use the original study directory as input and a separate directory for the new runs.

```sh
uv run lab mounted-pointer runs/round3 runs/round3-mounted --workers 1 --budget 1.90
uv run lab mounted-report runs/round3 runs/round3-mounted
```

Only the first command makes model requests. It has its own budget and reuses the existing conversations, workspaces and curator text. To compare saved runs offline, use the second command alone. It writes `results.jsonl` in the mounted directory and distinguishes file access from full changelog text in tool output.

## Round 2 · Comparing discovery commands

The [interface study](reports/discovery-interfaces.md) compares a short list, richer metadata and ranked lexical search. These commands exist only in disposable lab workspaces. No SDK changes or embeddings are required.

Run `uv sync --locked` and set `OPENAI_API_KEY` for Luna or `ANTHROPIC_API_KEY` for Haiku. This six-trial live check uses Luna. Native trials use synthetic workspaces and compare JSON answers on the host. They need neither a benchmark download nor a VM.

```sh
uv run lab interfaces runs/check --models luna --suites find --sizes 8 --cases game negative
uv run lab interface-report runs/check
```

For the full native comparison, omit the filters. The following commands run 108 explicit discovery trials and 48 ordinary tasks with both models. Only the explicit trials ask agents to find earlier work.

```sh
uv run lab interfaces runs/interfaces --budget 4.80 --workers 3
uv run lab interface-report runs/interfaces
```

| Arm | Available interface |
| --- | --- |
| `isolated` | No history or directory. Used for ordinary tasks only. |
| `short` | `ws-sessions ls [--json]` with IDs and summaries |
| `rich` | Also `ls --long` and `info ID`, including keywords, file and usage |
| `search` | Also `search WORDS...` over the same metadata, up to ten hits |

All directory commands support `--json`. Lists emit an array. `info` emits one object. The plain listings keep each record on one line for `grep`. Agents can inspect actual files with `ws-git show ID:FILE`. The ranker sums inverse document frequencies of matching case-insensitive alphanumeric tokens. A missing term contributes zero and ties retain list order.

The default of one worker runs trials serially. Up to three workers can share one budget across both providers and all suites in a directory. A worker reserves the maximum cost of each request, so more workers require more budget headroom. Use a fresh directory for a different budget or a protocol change. Repeating a command skips graded trials. A provider failure stops scheduling new trials after the current workers finish.

### Transfer to ordinary benchmark tasks

Reuse the two frozen histories from the [pilot recipe](#try-the-discovery-pilot) below. Each needs six learning runs and two description runs with the same provider and local executor. To produce them from scratch, use the pilot commands with `--limit 1 --conditions guided`. Those setup calls have their own budgets. The transfer suite uses only the histories and descriptions, never evaluated solutions. It adds 16 T5 trials on pagination and daylight saving time. E3 and E4 stay reserved for validation.

```sh
uv run lab prepare
uv run lab interfaces runs/interfaces --budget 4.80 --workers 3 --suites transfer \
  --luna-history runs/luna --haiku-history runs/haiku
uv run lab interface-report runs/interfaces
```

For Dud grading, prepare with `--grader dud` and run `uv run --extra dud lab interfaces` with the same grader flag. Always use a single directory for all suites that should share the ceiling.

`interface-report` writes `results.jsonl` with outcomes, token usage, cost, tool actions, successful Python source reads, terminal errors and ranked queries with returned IDs. The `source` column counts trials with a successful `ws-git show ID:*.py`. A command invocation alone cannot establish reuse. Inspect `events.json` for command arguments and pre-pipeline results, and `trace.json` for what reached the model. `--rescore-native` checks saved native responses against the current answer keys, writes separate `rescore.json` files and uses them in this and subsequent reports. It makes no model calls.

## Set up SkillEvolBench

Use a Mac or Linux machine with Git, [uv](https://docs.astral.sh/uv/) and either Docker or a working [Dud VM setup](https://github.com/ashenfad/dud). From this checkout, the following steps need no model key.

```sh
uv sync --locked
uv run pytest -q
uv run lab prepare
uv run lab check
```

`prepare` fetches the 24 selected tasks at the revision in [the experiment file](experiments/discovery.toml) and builds a local Docker grading image. `check` grades a broken pagination project and its reference solution. Expect 0.6333 and 1.0000.

To use Dud instead of Docker, use these commands. The VM needs vfkit on macOS or KVM and Firecracker on Linux. The first boot may fetch the guest image and packages.

```sh
uv run --extra dud lab prepare --grader dud
uv run --extra dud lab check --grader dud
```

The **agent executor** and **grader** are independent. The agent normally uses termish and sandboxed Python. Add `--executor dud` for a real Bash guest. Use `uv run --extra dud` whenever either component needs Dud. Grading always uses a separate disposable environment with networking disabled. No model runs occur in CI.

## Try the discovery pilot

The `lab run`, `lab interfaces`, `lab returning` and `lab mounted-pointer` commands make model requests, as do the Round 4 and Round 5 live stages. Set `OPENAI_API_KEY` for Luna or `ANTHROPIC_API_KEY` for Haiku in the shell. The lab sends public task files and, in the discovery conditions, prior model outputs to the selected provider. Keep private content out of experimental workspaces.

```sh
uv run lab run runs/luna --model luna --families E2-LS3 E6-LS4 --limit 2 \
  --conditions isolated guided shared catalog
uv run lab report runs/luna

uv run lab run runs/haiku --model haiku \
  --families E2-LS3 E6-LS4 --limit 2 --conditions isolated guided shared catalog
uv run lab report runs/haiku
```

To grade locally with Dud, use `uv run --extra dud lab run` and add `--grader dud` to both runs. Luna uses OpenAI Responses with `gpt-6-luna`. Haiku uses `claude-haiku-5-5`. Use a new directory for each model, executor or family selection.

The two-family example makes six history runs, two catalog runs and eight evaluation runs per model. Each agent run can make up to 15 model requests by default. For a smaller check use `--conditions isolated --limit 1`. For history alone use `--history-only`. Without filters, all four families run with the isolated and guided conditions. Explicitly select all four conditions for the 64-run experiment.

### What changes between conditions?

| Condition | Visible to the new agent |
| --- | --- |
| isolated | The task's starter project |
| shared | Also a plain list of earlier session IDs |
| catalog | Also a short agent-written description for each ID |
| guided | Also a pointer to the three related prior sessions |

Each learning task (T1–T3) starts independently. Retain partial work, too. Generate descriptions in shuffled batches of three from filenames, initial requests and final replies. The author never sees evaluation tasks or grades. Earlier files and agex runs are restored into a fresh store per trial. Agents can search `catalog.txt` and inspect code and traces with `ws-git`. No evaluated session can see another evaluation's output.

Evaluate T4 (changed context) across the selected families before T5 (adversarial case) and T6 (composition). `--limit` counts evaluation tasks. Conditions rotate per task. The task families cover pagination, key alignment, record reconciliation and meeting scheduling. These are **adapted experiments**, unsuitable for direct leaderboard comparison.

### Cost, resume and inspection

The default budget is USD 5 per directory. Set `--budget` when starting a run. A ledger reserves the cost of a full context at high rates before each call, then adjusts using returned usage. This can stop a run well before the budget, particularly below $1.12 for Haiku. Unreported usage keeps the reservation. Estimates use [OpenAI](https://developers.openai.com/api/docs/models/gpt-6-luna) and [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) standard API rates, including conservative cache-write estimates. Check rates before running large batches.

Repeat a command to skip completed runs and grade any saved submissions still awaiting a score. You can add conditions and increase the evaluation limit on the same frozen corpus. A process killed mid-task can repeat that task. A recorded provider error stops the experiment to avoid silently retrying it.

- `lab report DIRECTORY` prints paired comparisons and writes `results.jsonl`. A session ID in a tool argument indicates interest, not proof that a prior solution helped.
- Each trial saves `request.json`, `trace.json`, `tree.tar`, `result.json` and, where applicable, `grade.json`. Inspect them locally. Never execute generated submissions on the host.
- `lab rescore DIRECTORY` runs saved submissions through the grader again without calling a model. It preserves the original and writes `rescore.json`.
- Keep artifacts under ignored `runs/`. Publish only reviewed summaries. Upstream tasks stay in ignored `.data/`.

### Differences from upstream

The lab removes family IDs from headings and omits Dockerfiles, hidden tests and reference solutions from the worker tree. Locally, the adapter provides a fallback for missing `__file__` and resolves mock API dataclass annotations eagerly. The data tasks receive pandas 2.2.3. The grader runs the pinned test scripts with their Python dependencies preinstalled, skipping their network install step. It records both outcome and process checks. A task can produce correct output yet fail an implementation-specific check. A model that runs out of steps may still have written a passing project.

In an initial check, the unmodified cursor pagination starter (E2-LS3-T2) threw before its verifier emitted a score. Missing reports are surfaced as errors. The lab does not silently count them as failed checks.
