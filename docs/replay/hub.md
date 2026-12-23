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

The second command clones agex-studio into the ignored `.data/agex-studio`
at the commit pinned in [`hub.py`](../../src/agex_lab/hub.py) and installs
its dependencies. Set `AGEX_STUDIO` to use another clean checkout of the
same commit. The driver only reads it.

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

## Write a round

```python
from agex_lab.hub import Hub

with Hub(sessions, script=script, pages=pages) as hub:
    hub.send("reader", "When is G-417 next due?")
    hub.tick(tomorrow)  # runs the schedules that are due
    after = hub.collect()
```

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

- **No browser tool.** Agents have no `browser`, `test_app` or
  `request_sites`. Saved pages could reach the Hub's browser through the
  `dial` and `args` options of `createManagedBrowser`, with a local HTTPS
  server and a test certificate. That isn't built.
- **Code needs Chromium.** `run_ts` fails unless you pass `chromium=True`.
  Install it with `pnpm exec playwright install chromium` in the checkout.
  Set `AGEX_LAB_BROWSER=1` to include its test. npm packages count as web
  pages, so save the ones a task imports.
- **Only schedules follow the clock.** Commits, runs and `date` use the
  computer's time.
- **One model for each Hub.** Delegates use it too.
- **Sessions start with files and no conversation.** Send prompts first to
  give one a history.
