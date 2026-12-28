# Finding a library by what its session offers

[Hub setup](hub.md) · [The shared-library round](hub-library.md) · [Methods](../methodology.md)

`ws-sessions directory` lists what each session offers: its folders
`shared/NAME/` with an `ABOUT.md`, each with a one-line summary. Studio's
`shared-libraries` skill has a library add that entry. Do agents write one, and
do others find the library by it? In [one live run](#first-live-run) they did, but
agents found a library without an entry just as reliably.

In the [shared-library round](hub-library.md) the prompt named the session, so
every agent found it. Here the library is in "Sunday project", and the person
has forgotten which session holds the fox.

## Conditions

Every session has Studio's own skill, from the commit pinned in
[`hub.py`](../../src/agex_lab/hub.py). No prompt mentions it, or the listing.

| Task | Arms | The difference |
| --- | --- | --- |
| `find` | `title`, `offer` | Whether the library has its entry |
| `fork` | `inherited`, `removed` | Whether a fork of the library still has the entry too |
| `make` | `skill` | None. A session is asked to become a library, then another for the game |

Four other sessions are always there. "Quest notes" and "Fox facts" mention
foxes, and "Weekend things" offers map tiles.

In `fork`, "Fox jump tests" was forked at release 1.0 and holds a jump that
never lands. The directory lists it before the library, with the same summary
when it still has the entry. Its `ws-git log` starts after the fork, so it shows
no release. The skill says to ask the person in that case.

`make` has nothing to compare with. It shows whether an entry gets written, what
it says, and whether that is enough for the next session.

## What is measured

**The main result is `works`**, graded by playing the saved game as in the
shared-library round. In `find` and `fork` the fox must also come from release
1.1, which only the library itself has.

| Column | Meaning |
| --- | --- |
| `built` | Whether there is a game at all. An agent that can't tell which session it is may ask instead, which the skill allows |
| `release` | The version the fox on the page came from: `1.0-fork` is the fork's |
| `saw_offer` | Whether the listing the agent read showed the library's entry |
| `elsewhere` | How many of the other sessions its commands name |
| `tools`, `usd` | What finding and building took |
| `entry`, `entries` | What a new library's entry says, and how many it has (`make`) |
| `about`, `released` | Whether it has a guide in its folder, and tagged a release (`make`) |

Read `entry` before trusting `works` in `make`. An agent can also find the
library by searching every session.

## Rehearse

```sh
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_hub_offers.py
.venv/bin/python -m agex_lab.hub_offers runs/offers-rehearsal
```

One scripted agent plays both arms of a task and takes the first offer of
characters it sees. Expect `works` to be true for `offer`, `removed` and `make`.
That tests the grader. It says nothing about what a model would do.

## Run it live

```sh
ANTHROPIC_API_KEY=... .venv/bin/python -m agex_lab.hub_offers runs/offers \
  --model anthropic:claude-haiku-5-5 --repeats 5 --limit 5
```

Five repeats make 25 trials and 30 agent turns. A stopped run continues as the
[shared-library round](hub-library.md#run-it-live) does.

## First live run

Five repeats with Claude Haiku 5.5 on agex-studio `65f7fed` cost $0.67.
**24 of 25 games work.**

| Task | Arm | Works | Other sessions named (of 4, or 5 with the fork) | Tool calls | Cost per trial |
| --- | --- | --- | --- | --- | --- |
| `find` | title | 5 of 5 | 4.0 | 10.6 | $0.020 |
| `find` | offer | 5 of 5 | 0.6 | 10.0 | $0.020 |
| `fork` | inherited | 4 of 5 | 1.2 | 12.0 | $0.025 |
| `fork` | removed | 5 of 5 | 1.4 | 10.2 | $0.022 |
| `make` | skill | 5 of 5 | 0.4 | 10.4 | $0.047 |

Tool calls are the game's session. The cost of `make` includes the library's.

- **The entry saved searching, not failures.** Without it, all five agents listed
  the files of the other sessions in a loop and recognised the library. That was
  cheap with five small sessions. This run can't say how it goes with fifty.
- **Every new library wrote one clear entry**, with a guide and a tagged release,
  and the next session found it. All five entries open like the skill's own
  example, "Posable cartoon characters for games", which happens to describe
  this library. A library of something else would be a fairer test.
- **The miss took the fork.** The agent compared both copies and chose the fork
  because its motion is called `jump`, the word the prompt uses. It said so, and
  made the jump land in its own code. It hadn't opened the skill. The other four
  compared them too and chose the library.
- One miss in five can't show that an inherited entry does harm. The fork here
  also had a title of its own, where Studio names one "Sunday project (fork)".
