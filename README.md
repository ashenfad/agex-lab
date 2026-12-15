# agex-lab

How do agents find, reuse and maintain each other’s work? This lab runs [agex](https://github.com/ashenfad/agex) in disposable [nontainer](https://github.com/ashenfad/nontainer) workspaces. It compares matched tasks across different tools, instructions and histories, then grades the saved work independently of the agent’s final reply.

## Get started

On macOS or Linux, install [uv](https://docs.astral.sh/uv/) and run the local checks. No model keys are needed.

```sh
uv sync --locked
uv run --locked pytest -q
uv run --locked lab --help
```

- [Try the local memory curator](reports/curator.md) offline with the experimental nontainer SDK.
- [Try a small discovery experiment](reports/early-studies.md#round-2--comparing-discovery-commands) with synthetic workspaces and a model key.
- [Run the SkillEvolBench pilot](reports/early-studies.md#set-up-skillevolbench) with Docker or Dud.
- [Inspect Studio’s instructions](reports/skills-and-primers.md#reproduce) offline with a separate Studio environment.

Live runs send tasks and workspace material to model providers and can incur charges. Use synthetic data. Keep raw traces in ignored `runs/` and upstream fixtures in `.data/`. Run generated submissions only in the experiment’s isolated graders.

## Lab notes

[Commons findings, SDK compatibility and a proposed calendar constraint task](reports/commons-consolidation.md)

| Round | Study |
| --- | --- |
| 33 | [Watch formats after an inventory handoff](reports/round-33.md) |
| 32 | [What agents tell us after the task](reports/round-32.md) |
| 31 | [How many calls do readers and curators need?](reports/round-31.md) |
| 30 | [Can another session act on the answer?](reports/round-30.md) |
| 29 | [What belongs in a watched overview?](reports/round-29.md) |
| 28 | [Does a workspace overview help readers?](reports/round-28.md) · [Curation benchmark roadmap](reports/curation-benchmark.md) |
| 27 | [What does the curator remember?](reports/round-27.md) |
| 26 | [Finding owners before services exist](reports/round-26.md) |
| 25 | [Who initiates sharing?](reports/round-25.md) |
| 24 | [Native service discovery, sharing and isolated writes](reports/round-24.md) |
| 23 | [Browser libraries and adopting a shared shift grid repair](reports/browser-libraries.md) |
| 22 | [Sharing offers and recovery after a user request](reports/sharing.md) |
| 21 | [Workplace apps, live data and optional clients](reports/workplace.md) · [SDK replay](reports/workplace-sdk.md) |
| 20 | [A calendar service and an optional Python client](reports/calendar-service.md) |
| 19 | [Imports and extending managed libraries](reports/extensions.md) |
| 18 | [Standing permission for dependency fixes](reports/standing.md) |
| 17 | [Passive updates and maintainer outreach](reports/communication.md) |
| 16 | [An upstream calendar fix and returning consumers](reports/upstream.md) |
| 15 | [Advertising work versus packaging libraries](reports/advertising.md) |
| 14 | [Authoring shared libraries and opening the commons](reports/authoring.md) |
| 13 | [Studio skills and primers on the editable stack](reports/skill-recheck.md) |
| 12 | [Studio trials](reports/skills-and-primers.md) and [instruction audit](reports/studio-instructions.md) |
| 11 | [Python runtime and testing](reports/runtime-ergonomics.md) |
| 10 | [Teaching library reuse](reports/reuse-primer.md) |
| 9 | [Choosing between conflicting sources](reports/source-and-reuse.md) |
| 8 | [An evolving ecosystem](reports/evolving-ecosystem.md) |
| 7 | [Shell and Python ergonomics](reports/ergonomics.md) |
| 6 | [Local SDK integration](reports/commons-integration.md) |
| 5 | [Discovery and vendoring](reports/commons-discovery.md) |
| 4 | [The commons](reports/commons.md) |
| 3 | [Returning sessions](reports/returning-sessions.md) and [mounted changelogs](reports/mounted-pointer.md) |
| 2 | [Discovery interfaces](reports/discovery-interfaces.md) |
| 1 | [Discovery pilot](reports/discovery-pilot.md) |
