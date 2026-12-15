# agex-lab

How do agents find, reuse and maintain each other’s work? This lab runs [agex](https://github.com/ashenfad/agex) in disposable [nontainer](https://github.com/ashenfad/nontainer) workspaces. It compares matched tasks across different tools, instructions and histories, then grades the saved work independently of the agent’s final reply.

## Get started

On macOS or Linux, install [uv](https://docs.astral.sh/uv/) and run the local checks. No model keys are needed.

```sh
uv sync --locked
uv run --locked pytest -q
uv run --locked lab --help
```

- [Check the SDK setup and replay Rounds 24–33](replay.md) with scripted providers.
- [Try the local memory curator](reports/curator.md) offline with the experimental nontainer SDK.
- [Try a small discovery experiment](reports/early-studies.md#round-2--comparing-discovery-commands) with synthetic workspaces and a model key.
- [Run the SkillEvolBench pilot](reports/early-studies.md#set-up-skillevolbench) with Docker or Dud.
- [Inspect Studio’s instructions](reports/skills-and-primers.md#reproduce) offline with a separate Studio environment.

Live runs send tasks and workspace material to model providers and can incur charges. Use synthetic data. Keep raw traces in ignored `runs/` and upstream fixtures in `.data/`. Run generated submissions only in the experiment’s isolated graders.

## Lab notes

[Browse the reports for Rounds 1–33](reports/README.md).
