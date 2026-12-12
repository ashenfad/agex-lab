# Does a catalog lead agents to prior work?

On two tasks per model, explicitly pointing at the related sessions prompted a `ws-git` lookup in **4 of 4** trials. A searchable catalog alone prompted one lookup, and a plain list of IDs prompted two. Tool arguments included `catalog.txt` in all 12 trials with prior work available. Looking up a session does not establish that the agent reused anything successfully.

## Design

Each model independently attempted three pagination and three meeting scheduling projects, then wrote two batches of descriptions. Each of its eight evaluation runs started in a fresh workspace with the same starter for that task. The three sharing conditions used frozen copies of that model's six earlier sessions, including partial solutions. Guided agents got the catalog plus three related IDs chosen by task family. The pilot started with isolated and guided pagination, then resumed to add the other conditions and scheduling.

We used the [discovery experiment](../experiments/discovery.toml) with `--families E2-LS3 E6-LS4 --limit 2 --conditions isolated guided shared catalog`, a 15-step limit, local nontainer execution and separate Dud graders. Models were `gpt-6-luna` and `claude-haiku-5-5`. Across 32 runs, the estimated model cost was **$0.1724** including history and descriptions ($0.0637 for 132 Luna requests and $0.1087 for 105 Haiku requests). This excludes initial adapter checks.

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
