# Working on data with and without Python

[Hub setup](hub.md) · [The routes round](hub-routes.md) · [Methods](../methodology.md)

A Hub with Python installed gives its agents `python` in the terminal, and since
agex-studio `b283f02` also a `run_python` tool and a cache that both share. Do
agents get more data work right with Python than with `run_ts` alone? Does
`run_python` add anything to the command? In [the first live run](#first-live-run),
neither showed in the answers. Agents without Python got everything right too, in
more time and code.

## Conditions

One session holds the files. No prompt mentions Python, a tool or a library.

| Arm | What the agent has for data |
| --- | --- |
| `none` | `run_ts`, which can import npm packages |
| `command` | Also `python` in the terminal, and the `python-data` skill |
| `tool` | Also `run_python`, the shared cache, and the skill that explains them |

`command` runs agex-studio `20603cb`, the last commit before `run_python`. Its
instructions and skill are the ones agents had then. The two commits also differ
in one release of `agex-ts` and `@agex-ts/world`.

| Task | Turns | What the person asks |
| --- | --- | --- |
| `clean` | 1 | Tidy a raw export of 1,200 orders, join it to an Excel file, save revenue against target for each region and month, and name the worst miss |
| `follow` | 3 | Drop the mistakes from 60,000 bike rides and describe the rest. Then name the busiest weekend station, then draw a chart. What was dropped stays dropped |
| `model` | 2 | Fit a linear regression on one year of homes and test it on the next. Then use the same model on 25 new homes |

The mistakes are ones that give a plausible wrong answer:

- **`clean`:** dates, prices, shop names and statuses are each written several
  ways. Some orders appear twice, written differently, so comparing whole rows
  misses them.
- **`follow`:** forgetting the first message's rule changes both later answers.
- **`model`:** insulation has three levels that aren't evenly spaced, so treating
  them as 0, 1 and 2 gives another error. scikit-learn isn't installed, and the
  cache won't keep a fitted object, but numpy and the coefficients are enough.

[`tables.py`](../../src/agex_lab/worlds/tables.py) makes the files, the same each
time, and works out the answers.

## What is measured

**The main result is `works`**, which needs every one of the task's own columns:

| Task | Columns |
| --- | --- |
| `clean` | `table`, the saved file is right in every row. `told`, the reply has the region, month and shortfall |
| `follow` | `left` and `median` in the first reply. `station`, with its count. `chart`, the reply shows one with the right count for each month and kind of rider |
| `model` | `error`, within 0.6 kWh. `table`, each prediction within 0.2% and the highest first. `told`, the home that needs the most |

A chart that the grader can't read counts as right, and `chart_unread` says so.
That is a picture, or one whose labels don't say which month or rider a count is
for. **Look at those by hand.** `chart_kind` is what it was saved as.

How the agent went about it:

| Column | Meaning |
| --- | --- |
| `python`, `run_python`, `ts` | Calls that ran Python in either way, or tried to, `run_python` alone, and TypeScript |
| `failed` | Of those, the ones that ended in an error |
| `silent` | Python that showed nothing. Some only saved a file, as intended |
| `bare_end` | Python typed into the terminal whose last line is a value it never prints |
| `bad_quoting` | Commands the terminal couldn't parse |
| `skill` | It read the `python-data` skill |
| `cached`, `cache_read`, `cache_refused` | Calls that wrote to the cache or read it, and values it wouldn't take |
| `reread` | Calls after the first turn that went back to the raw file |
| `refused` | Modules it tried to import and couldn't, such as scikit-learn |
| `packages` | npm packages it imported |

## Rehearse

```sh
.venv/bin/python -m agex_lab.hub --python
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_hub_python.py
.venv/bin/python -m agex_lab.hub_python runs/python-rehearsal
```

The first command needs [uv](https://docs.astral.sh/uv/). It installs the Hub's
Python and the older agex-studio under `.data`. Expect `works` to be true for
`tool` in every task and for `command` in `follow`. The other scripted agents
each make one of the mistakes above.

## Run it live

```sh
ANTHROPIC_API_KEY=... .venv/bin/python -m agex_lab.hub_python runs/python \
  --model anthropic:claude-haiku-5-5 --repeats 1 --limit 4
```

Five repeats, 45 trials, cost $0.57 and took about 15 minutes. To check a change
to the grader first, run it with `--repeats 1`. A later run with more keeps those
trials.

Two things are different from the other rounds:

- **The agents' Python runs on your computer, as you.** Its code is checked, but
  the operating system doesn't limit it.
- **`run_ts` imports from the real esm.sh.** Without that, `none` couldn't read
  an Excel file, as it can in use. The rehearsal imports nothing. Nothing else
  reaches the web.

## First live run

Five repeats with Claude Haiku 5.5.

| Task | Arm | Works | Seconds | Tokens written | Cost per trial |
| --- | --- | --- | --- | --- | --- |
| `clean` | none | 5 of 5 | 29.7 | 5,781 | $0.016 |
| `clean` | command | 3 of 5 | 25.5 | 4,647 | $0.017 |
| `clean` | tool | 5 of 5 | 24.2 | 4,777 | $0.016 |
| `follow` | none | 5 of 5 | 18.2 | 2,180 | $0.011 |
| `follow` | command | 5 of 5 | 13.9 | 1,542 | $0.011 |
| `follow` | tool | 5 of 5 | 12.8 | 1,652 | $0.012 |
| `model` | none | 5 of 5 | 18.2 | 3,245 | $0.011 |
| `model` | command | 5 of 5 | 15.7 | 1,963 | $0.010 |
| `model` | tool | 5 of 5 | 15.0 | 1,882 | $0.010 |

- **Python made the work shorter, not more often right.** Agents without it wrote
  their own CSV parser and least squares, and read the Excel file with an npm
  package. They wrote 21% to 72% more tokens than `tool` and took 21% to 42%
  longer. The cost was about the same.
- **One pandas call caused both failures.** `pd.to_datetime(dates, format="mixed",
  dayfirst=True)` reads `2026-02-03` as 2 March. Six of the ten Python agents in
  `clean` used it, three in each arm. Four noticed that repeats of an order then
  disagreed and fixed it. The other two saw the same sign, went on,
  and reported South's February as £4,400 when it was £11,983.
- **So 3 of 5 against 5 of 5 says nothing about `run_python`.** The same mistake
  came up as often with it, and was caught.
- **The command gave no trouble.** Nobody forgot to print, and no command failed
  to parse.
- **`run_python` was used for two tasks of the three.** In `model` every agent
  typed `python3 -c` into the command that first looked at the file, and stayed
  there. None of those ten agents read the skill.
- **Nobody used the cache.** One agent wrote to it, and none read from it. Every
  agent with a second question went back to the raw file, which took a moment at
  this size.
- **Nobody missed a library.** Every `model` agent with Python went straight to
  numpy.

The three first trials of `follow` were set aside. The agent without Python was
one ride short, because JavaScript took the times as the computer's own and an
American clock change fell inside a ride. No ride in the file touches such a
night now, and all three were run again.

It is one model, five repeats and tasks that turned out easy. Larger files, where
reading one again is slow, would be a fairer test of the cache.
