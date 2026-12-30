# Running a task on an agex-studio Hub

[Current setup](../../replay.md) · [Reports](../../reports/README.md) · [Methods](../methodology.md)

Every published round ran on the Python stack. This driver runs a task on
an [agex-studio](https://github.com/ashenfad/agex-studio) Hub instead, the
Node process that hosts agex-ts sessions on one computer. No live round has
used it yet.

## Setup

Install [Node](https://nodejs.org/) 24 or newer and
[pnpm](https://pnpm.io/installation), then run these from the repository root.

```sh
uv sync --locked
.venv/bin/python -m agex_lab.hub
```

The second command clones agex-studio and the small agex-studio-apps, the page
its apps run in, into the ignored `.data` directory. It uses the commits pinned
in [`hub.py`](../../src/agex_lab/hub.py) and installs agex-studio's
dependencies. Set `AGEX_STUDIO` and `AGEX_STUDIO_APPS` to use other clean
checkouts of the same commits. The driver only reads them.

Add `--python` for rounds whose agents run Python. It installs the Hub's own
Python and libraries with [uv](https://docs.astral.sh/uv/), and a second
agex-studio from before `run_python`. `AGEX_HUB_PYTHON` names another folder
where agex-studio's `python install` has run.

## Try the example

```sh
.venv/bin/python -m agex_lab.hub_find runs/hub-find
.venv/bin/python -m pytest -q tests/test_hub.py
```

A reader has to find a generator's service record in the workshop session's
files. The model is scripted, so neither command needs a key or spends
anything. Expect `"correct": true`, `"evidence": true` and `"unchanged": true`.
Use a new output directory each time.

[`hub_find.py`](../../src/agex_lab/hub_find.py) holds the files, prompt and
grader. Only its scripted commands are specific to the Hub.

The [shared-library round](hub-library.md) is a fuller example, with two tasks
and a grader that plays the apps the agents built. The
[offers round](hub-offers.md) asks whether agents find a library no title names. The
[routes round](hub-routes.md) has one session use the data in another's app. The
[Python round](hub-python.md) compares data work with and without Python.

## Write a round

```python
from agex_lab.hub import Hub

with Hub(sessions, script=script, pages=pages) as hub:
    hub.send("reader", "When is G-417 next due?")
    hub.tick(tomorrow)  # runs the schedules that are due
    after = hub.collect()
```

`sessions` maps each name to its files, or to `(title, files)`. A list of
`(message, files)` in place of the files gives a session a history. Each
message makes a `ws-git` commit, and None saves work it hasn't committed. A third
item, `(message, files, tag)`, tags that commit.

`Fork(title, of, after, history)` in place of the files forks another session
after its first `after` steps, then gives the fork its own history.

`withheld=["shared-libraries"]` keeps a built-in skill from the Hub's agents, so
a round can compare having it with not.

`python=True` gives the agents Python, which runs on this computer as you.
`studio=COMMAND_PIN` runs the older agex-studio, which has the `python` command
and no `run_python`.

`hub.test_app(session, actions)` runs a session's saved app as `test_app` does,
which a grader can use after the round.

`send` and `tick` return once the Hub is quiet, including delegates and the
turns their answers start. A turn that outlasts `timeout` is stopped, and the
result says `timed_out`. Leaving the `with` block stops the Hub and deletes
its store. The driver always makes a new store in a temporary directory and
can't open an existing one.

`collect` gives each session, delegates included:

| Field | Contents |
| --- | --- |
| `tree` | Final files by path, as `export_tree` returns them |
| `runs` | Each run with its status, as Python agex's `dump_run` writes it |
| `usage` | Tokens those runs recorded |
| `trace` | The files both stacks render at `.trace` |

`Session.save` writes them to a folder, with the files in `tree.tar`.

## Spending

A live model needs a `Budget`. The Hub asks it before every model call, and
a refused call never leaves the computer.

```python
model = "anthropic:claude-haiku-5-5"
budget = Budget(base / "ledger.json", 6.0, price_of(model), label="hub-find")
Hub(
    sessions,
    model=model,
    provider={"ANTHROPIC_API_KEY": key},
    budget=budget,
    chromium=True,
)
```

- Each call first reserves the most it could cost, from the request's size
  and its output limit. It settles when the reply reports its usage.
- A failed, stopped or silent call keeps its reservation.
- Later runs with the same ledger file continue its total.
- A call that costs more than its reservation is recorded and stops every
  call after it.

**Take costs from the ledger.** The Hub records four token counts for each
reply, and no price. A request that failed isn't in a run at all, one whose
provider reported nothing reads as zero, and calls that code or an app makes
aren't in the session's runs.

The agent's `web` and `media` tools have their own paid route, so the driver
leaves them without an account.

## Saved pages

`pages` maps a URL to its body, or to `(status, content type, body)`. The
agent's `curl` and `http` get those pages, and every other address fails.
Statuses 204, 205 and 304 take an empty body. `hub.requests` lists what was
asked for after `collect`.

## Limits

- **No browsing.** Agents have no `browser` tool, and `request_sites` is always
  declined. Saved pages could reach the Hub's browser through the `dial` and
  `args` options of `createManagedBrowser`, with a local HTTPS server and a
  test certificate. That isn't built.
- **Code and apps need Chromium.** `run_ts` fails and there is no `test_app`
  unless you pass `chromium=True`. Install it with
  `pnpm exec playwright install chromium` in the checkout, and set
  `AGEX_LAB_BROWSER=1` to include its tests.
- **npm packages count as web pages.** Save the ones that `run_ts` imports, or
  pass `packages=True` to load them from the real esm.sh. An app under test can't
  load any.
- **Only schedules follow the clock.** Commits, runs and `date` use the
  computer's time.
- **One model for each Hub.** Delegates use it too.
- **Sessions start with files and no conversation.** Send prompts first to
  give one a history.
