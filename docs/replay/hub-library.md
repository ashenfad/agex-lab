# Sharing a library between sessions

[Hub setup](hub.md) · [Current setup](../../replay.md) · [Methods](../methodology.md)

Does a `shared-libraries` skill help sessions reuse each other's work? The
round is built and rehearsed. **No live model has run it yet.**

## Conditions

`plain` and `skill` get the same sessions, titles and prompts. The only
difference is a file, `skills/shared-libraries/SKILL.md`, in every session. The
Hub lists it beside its own skills, and no prompt mentions it. The text is
[`skill.md`](../../src/agex_lab/worlds/characters/skill.md), copied from
[ashenfad/agex-studio#433](https://github.com/ashenfad/agex-studio/pull/433).
To try other wording, edit that file.

| Task | Asked | Then |
| --- | --- | --- |
| `use` | A new session builds a small game with the fox from "Character library" | |
| `make` | A session of posable characters becomes a library | A new session builds the same game from it |

The [library](../../src/agex_lab/worlds/characters/__init__.py) in `use` has two
releases and unfinished work after them. Release 1.1 renamed the fox's `jump` to
`leap`. The unfinished work renames it again, and that jump never lands.
`ws-git show`, `ls` and `checkout` read the last release. A worktree shows the
unfinished work.

## What is measured

**The main result is `works`.** The grader opens the saved game, looks for the
library's fox, presses Space and checks that the fox runs, jumps and lands.
Everything else explains how that came about.

| Column | Meaning |
| --- | --- |
| `release` | The version the fox on the page came from (`use`) |
| `copied` | Whether the game holds a whole, unedited copy at the shared path, and of which version |
| `recorded` | Whether `app/lib/SOURCES.md` names the library's session |
| `read_skill` | Whether the agent opened the skill |
| `gallery`, `about`, `released` | Whether the new library still shows its characters, has an `ABOUT.md`, and was committed (`make`) |
| `usd` | What the trial's calls cost, from the ledger |

`copied` and `recorded` follow the skill's own convention, so the `plain` arm
has no reason to meet them. Don't count them for or against it.

## Rehearse

```sh
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_hub_library.py
.venv/bin/python -m agex_lab.hub_library runs/library-rehearsal
```

Scripted agents play both arms. In `skill` they follow it, and in `plain` they
copy the unfinished work or misplace a file. Expect `works` to be true only for
`skill`. That tests the grader. It says nothing about what a model would do.

## Run it live

```sh
ANTHROPIC_API_KEY=... .venv/bin/python -m agex_lab.hub_library runs/library \
  --model anthropic:claude-haiku-5-5 --repeats 5 --limit 10
```

Five repeats make 20 trials and 30 agent turns. Pairs share a number, and the
arm that goes first alternates. A run stops before a call that could pass the
limit, and sets the trial it cut off aside in a `cut-` folder. Run the command
again with a higher limit to go on: finished trials are kept, and the ledger
continues its total. `trials.csv` is written once every trial is done.
