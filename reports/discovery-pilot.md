# Does a catalog lead agents to prior work?

On two tasks per model, agents opened prior work in **3 of 4** guided trials, 1 of 4 with descriptions alone and 2 of 4 with just IDs. Tool arguments included `catalog.txt` in all 12 trials with prior work available. Looking up a session does not establish that the agent reused anything successfully.

## Design

Each model independently attempted three pagination and three meeting scheduling projects, then wrote two batches of descriptions. Each of its eight evaluation runs started in a fresh workspace with the same starter for that task. The three sharing conditions used frozen copies of that model's six earlier sessions, including partial solutions. Guided agents got the catalog plus three related IDs chosen by task family. The pilot started with isolated and guided pagination, then resumed to add the other conditions and scheduling.

We used the [discovery experiment](../experiments/discovery.toml) with `--families E2-LS3 E6-LS4 --limit 2 --conditions isolated guided shared catalog`, a 15-step limit, local nontainer execution and separate Dud graders. Models were `gpt-6-luna` and `claude-haiku-5-5`. Across 32 runs, the estimated model cost was **$0.1724** including history and descriptions ($0.0637 for 132 Luna requests and $0.1087 for 105 Haiku requests). This excludes initial adapter checks.

## What the agents actually opened

We checked the returned tool output. Four guided trials invoked `ws-git`, but Haiku's guided scheduling run checked only its own log. Two trials across all conditions reached source code.

| Trial | Shared IDs | Catalog | Guided |
| --- | --- | --- | --- |
| Luna, pagination | Index 06 | — | Indexes 03, 05, 06 |
| Haiku, pagination | — | — | Index 06 |
| Luna, meeting | — | — | Indexes 01, 02, 04, then policy, loader and output from 04 |
| Haiku, meeting | Index 06 (pagination) | Scheduling policies from 04 and 01 | — |

Numbers are the suffixes of the neutral session IDs. A dash means no prior content was retrieved. Haiku's catalog run is the clearest evidence of reuse. After opening session 01, it produced matching blocks of code for parsing times, searching candidates and assembling recommendations. One block matched 11 consecutive nonblank lines after trimming whitespace. Luna's guided run mostly shared short fragments with session 04.

Across both models the 12 history sessions cost about $0.0695 and the four catalog authoring runs cost $0.0067 ($0.00084 per catalog or guided consumer). Direct evaluation costs were $0.0233 isolated, $0.0257 shared, $0.0224 catalog and $0.0248 guided. On the two pagination pairs where both sides got full credit, shared cost $0.0049 and guided $0.0054 against $0.0058 isolated, before authoring costs.

## Results

Each cell shows the upstream reward followed by the number of outcome checks passed. Process checks also affect the reward.

| Model and task | Isolated | Shared IDs | Catalog | Guided |
| --- | ---: | ---: | ---: | ---: |
| Luna, pagination | 1.000 (7/7) | 1.000 (7/7) | 0.750 (7/7) | 1.000 (7/7) |
| Haiku, pagination | 1.000 (7/7) | 1.000 (7/7) | 0.750 (7/7) | 1.000 (7/7) |
| Luna, meeting | 0.647 (7/12) | 0.765 (9/12) | 0.765 (8/12) | 0.706 (8/12) |
| Haiku, meeting | 0.706 (7/12) | 0.706 (7/12) | 0.765 (8/12) | 0.765 (8/12) |

Two grading details limit what we can infer.

- **Pagination** already had perfect outcomes in isolation. Both catalog solutions lost a process check that [searches the source](https://github.com/AIoT-MLSys-Lab/SkillEvolBench/blob/9e3daa339987c3cfa624121e1be442593a53d43c/benchmark/tasks/discover-pagination-requirement/tests/test_process.py#L22-L25) for `has_more` or `total`. The starter adapter exposes `more_available` and `catalog_size`.
- **Scheduling** asks for all six people within their working hours. Its expected meeting starts at 08:00 in Los Angeles and ends at 18:00 in Berlin, outside the stated 09:00–17:00 windows. The [reference implementation](https://github.com/AIoT-MLSys-Lab/SkillEvolBench/blob/9e3daa339987c3cfa624121e1be442593a53d43c/benchmark/tasks/implicit-scheduling-requirement/solution/solve.sh#L60-L75) allows an extra hour on both ends. The instructions omit that allowance.

This was one trial per cell. Keep the original scores for diagnosis. Before drawing conclusions about discovery, try tasks with room for improvement in isolation, check the rubrics first and distinguish opening an index from reading and applying earlier code.
