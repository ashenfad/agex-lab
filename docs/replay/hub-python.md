# Working on data with and without Python

[Hub setup](hub.md) · [The routes round](hub-routes.md) · [Methods](../methodology.md)

A Hub with Python installed gives its agents `python` in the terminal, and since
agex-studio `b283f02` also a `run_python` tool and a cache that both share. Do
agents get more data work right with Python than with `run_ts` alone? Does
`run_python` add anything to the command? No live run has been made yet.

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
| `follow` | `left` and `median` in the first reply. `station`, with its count. `chart`, the reply shows one with every month's count for both kinds of rider |
| `model` | `error`, within 0.6 kWh. `table`, each prediction within 0.2% and the highest first. `told`, the home that needs the most |

A chart saved as a picture counts as right, and `chart_kind` says that it is
one. **Look at those by hand.**

How the agent went about it:

| Column | Meaning |
| --- | --- |
| `python`, `run_python`, `ts` | Calls that ran Python in either way, `run_python` alone, and TypeScript |
| `failed` | Of those, the ones that ended in an error |
| `silent` | Python that showed nothing. Some only saved a file, as intended |
| `bare_end` | Python typed into the terminal whose last line is a value it never prints |
| `bad_quoting` | Commands the terminal couldn't parse |
| `skill` | It read the `python-data` skill |
| `cached`, `cache_read`, `cache_refused` | Calls that wrote to the cache or read it, and values it wouldn't take |
| `reread` | Calls after the first turn that went back to the raw file |
| `refused` | Modules it tried to import and couldn't, such as scikit-learn |
| `packages` | npm packages it imported from esm.sh |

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

Start with one repeat, 9 trials, and read the transcripts to check the grader.
Then run it again with `--repeats 5`, which keeps those trials and adds 36.

**Expect 45 trials to cost $1 to $2** with Claude Haiku 5.5, and to take about
45 minutes. That is a guess from the earlier Hub rounds, where 50 trials cost
$0.008 to $0.061 each, at about $0.002 per model call. These tasks have up to
three turns, so the estimate allows 12 to 20 calls per trial.

Two things are different from the other rounds:

- **The agents' Python runs on your computer, as you.** Its code is checked, but
  the operating system doesn't limit it.
- **`run_ts` imports from the real esm.sh.** Without that, `none` couldn't read
  an Excel file, as it can in use. The rehearsal imports nothing, so this is
  first tried live. Nothing else reaches the web.
