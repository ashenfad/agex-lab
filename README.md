# agex-lab

How do agents find, reuse and maintain each other’s work? This lab runs [agex](https://github.com/ashenfad/agex) in disposable [nontainer](https://github.com/ashenfad/nontainer) workspaces. It compares matched tasks across different tools, instructions and histories, then grades the saved work independently of the agent’s final reply.

## Get started

On macOS or Linux, install [uv](https://docs.astral.sh/uv/) and run the local checks. No model keys are needed.

```sh
uv sync --locked
uv run --locked pytest -q
uv run --locked lab --help
```

- [Read what the lab learned through Round 60](reports/recipe-evidence.md).
- [Try the offline issue and patch comparison](replay.md#try-a-maintenance-handoff) or [browse the replay instructions for Rounds 24–60](replay.md).
- [Try the local memory curator](reports/curator.md) offline.
- [Try a small discovery experiment](reports/early-studies.md#round-2--comparing-discovery-commands) with synthetic workspaces and a model key.
- [Run the SkillEvolBench pilot](reports/early-studies.md#set-up-skillevolbench) with Docker or Dud.
- [Inspect Studio’s instructions](reports/skills-and-primers.md#reproduce) offline with a separate Studio environment.

Live runs send tasks and workspace material to model providers and can incur charges. Use synthetic data. Keep raw traces in ignored `runs/` and upstream fixtures in `.data/`. Run generated submissions only in the experiment’s isolated graders.

## Commons experiments

When a study enables Commons, use `with_commons(instructions, view)` from
[agex_lab.primers](src/agex_lab/primers.py) to include the active SDK primer once.
Keep scenario instructions separate. Pass `override=` only for an explicit
teaching comparison or historical replay. Check the rendered system message
before live trials. [Round 38](reports/round-38.md) follows this default.

## Maintenance experiments

With Nontainer’s Forge recipe enabled, use
[`owner_primer` and `reviewer_primer`](src/agex_lab/worlds/rental/maintenance.py)
for new Forge studies. These select the SDK's role text. Keep the project
brief, release policy and tool grants in the study. Use `override=""` for
the same tools without a role instruction. Mount the Forge skill once for
discovery. The [offline checks](tests/test_recipe_primers.py) compare the
owner conditions with Round 54 and verify the rendered agex skill catalog.
New maintainers get the counterexample instruction tested in Round 55.
Rounds 54 and 55 retain their original prompts for replay.

## Lab notes

[Browse the round reports](reports/README.md).
