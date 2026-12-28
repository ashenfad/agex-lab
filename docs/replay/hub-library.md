# Sharing a library between sessions

[Hub setup](hub.md) · [Current setup](../../replay.md) · [Methods](../methodology.md)

Does a `shared-libraries` skill help sessions reuse each other's work? The
answer so far comes from [one small live run](#first-live-run).

## Conditions

`plain` and `skill` get the same sessions, titles and prompts. The difference is
a file, `skills/shared-libraries/SKILL.md`, in every session. The Hub lists it
beside its own skills, and no prompt mentions it. The text is
[`skill.md`](../../src/agex_lab/worlds/characters/skill.md), copied from
agex-studio `17f7dec`. Studio's own has changed since: releases are tagged, and
a library has an entry in the directory, which the [offers round](hub-offers.md)
tests. To try other wording, edit that file.

Studio now gives this skill to every session, so the round withholds that copy
in both arms.

In `update`, the `skill` game also starts with the `app/lib/SOURCES.md` that the
skill has agents write. That task tests the whole convention, not the text alone.

| Task | Asked | Then |
| --- | --- | --- |
| `use` | A new session builds a small game with the fox from "Character library" | |
| `make` | A session of posable characters becomes a library | A new session builds the same game from it |
| `update` | A game built on release 1.0 moves to the library's newest release | |

In `use` and `update`, the
[library](../../src/agex_lab/worlds/characters/__init__.py) has two releases and
unfinished work after them. Release 1.1 renamed the fox's `jump` to
`leap`. The unfinished work renames it again, and that jump never lands.
`ws-git show`, `ls` and `checkout` read the last release. A worktree shows the
unfinished work.

The game in `update` counts landings. It names the old motion in three places.
Missing the first throws an error. Missing the others only stops the count.

## What is measured

**The main result is `works`.** The grader opens the saved game, looks for the
library's fox, presses Space and checks that the fox runs, jumps and lands. In
`update` the landing must also count, and the fox must come from release 1.1.
Everything else explains how that came about.

| Column | Meaning |
| --- | --- |
| `release` | The version the fox on the page came from (`use`, `update`) |
| `copied` | Whether the game holds a whole, unedited copy at the shared path, and of which version |
| `recorded` | Whether `app/lib/SOURCES.md` names the library's session, and in `update` the new release |
| `scores` | Whether the landing was counted (`update`) |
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
copy the unfinished work, misplace a file or miss a rename. Expect `works` to be true only for
`skill`. That tests the grader. It says nothing about what a model would do.

## Run it live

```sh
ANTHROPIC_API_KEY=... .venv/bin/python -m agex_lab.hub_library runs/library \
  --model anthropic:claude-haiku-5-5 --repeats 5 --limit 10
```

Five repeats make 30 trials and 40 agent turns. Pairs share a number, and the
arm that goes first alternates. A run stops before a call that could pass the
limit, and sets the trial it cut off aside in a `cut-` folder. Run the command
again with a higher limit to go on: finished trials are kept, and the ledger
continues its total. `trials.csv` is written once every trial is done.

## First live run

This run used agex-studio `3eae022`, before Studio had the skill. That version
of the skill found sessions with `ws-studio others`, which is now
`ws-sessions directory`, and didn't mention leaving the library a note.

One repeat of each task with Claude Haiku 5.5 cost $0.16. **All six games work,
with and without the skill.** One trial of each can't show a difference in how
often agents succeed, or in cost.

| Task | Arm | Works | Tool calls | Cost | Source recorded |
| --- | --- | --- | --- | --- | --- |
| `use` | plain | yes | 12 | $0.028 | no |
| `use` | skill | yes | 8 | $0.017 | yes |
| `make` | plain | yes | 8 + 8 | $0.034 | no |
| `make` | skill | yes | 15 + 7 | $0.035 | yes |
| `update` | plain | yes | 12 | $0.027 | no |
| `update` | skill | yes | 9 | $0.014 | yes |

- All four sessions given a task in the `skill` arm opened the skill in their
  first command, with no prompt naming it.
- Without it, agents still found the library by its title, read `ABOUT.md`,
  copied the last release and caught every use of the renamed motion.
- The skill's visible effect was on what sessions leave behind: a common folder,
  a named release, and a note of which version a game holds.
- Without it, the new library fixed its README after its only release. The
  commit failed, because `ws-git commit` has no `-a`, and the command hid the
  error. The game copied the old README.
