# A local Commons memory curator

[The recipe](../src/agex_lab/curator.py) gives one user a persistent agex session
named `.memory`. Its leading dot marks it hidden in the session directory. A host
can include `PEER` in a directory or omit it from everyday listings. Visibility
is a presentation choice. Use a disposable store with synthetic, same-user
sessions because `ws-git` can read branches beyond the discovery list.

## Try it offline

Use a nontainer checkout with the session directory, leading-dot IDs and
`ws-watch`. The lab lock predates these experiments. Install the local checkout in editable mode for this exercise. The locked environment skips the
integration tests without the experimental SDK.

```sh
uv sync --locked
uv pip install --no-deps -e /path/to/nontainer
.venv/bin/python -m pytest -q tests/test_curator.py
.venv/bin/python -m agex_lab.curator runs/curator
```

The command provisions a fresh local store or adds the branch to an existing
one. It refuses to replace `.memory`. It starts no background process and makes
no provider requests. Inspect the saved schedule and files with the same Python
environment.

```python
from nontainer import Store

with Store("runs/curator") as store, store.open(".memory", create=False) as ws:
    print(
        ws.terminal(
            "cat cron/review.cron instructions.md shared/memory/MEMORY.md"
        ).stdout
    )
```

[The tests](../tests/test_curator.py) use scripted agex providers for both a
planner and its reviewer. They advance a real scheduler without sleeping,
reopen a disk store, inspect stored traces, check the second review's new-run
markers and exercise a reader's first preview and later diff. They also check
failure, skipped work and a worker changing during review. No key is needed.

## Host loop

Give the curator the user's chosen top-level session IDs. Rebuild it with a
new list when that scope changes. It drops itself and SDK-marked delegates.
The directory grant on the scheduled command permits neither sending messages
nor starting helpers. Each five-minute check runs read-only.

```sh
ws-sessions directory --jsonl | python check.py | ws-wake -
```

The check reads activity tokens and two workspace JSON files. It never loads
transcripts. Empty conversations and activity already in `cursors.json`
produce no output, even when files changed. Failures appear in the scheduler
history.

Activity tracks ordered run IDs. A checkpoint can finish under the same ID.
After a wake, the host reads each candidate's last stored run at the pinned
head. If it is running, paused or interrupted, the host records that head in
`waiting.json` and skips the session. The same head stays quiet. A new head
triggers another check. Older abandoned drafts never block newer completed
runs. Register a trace source for every harness in scope.

The host owns the clock and the provider. Here is one way to run them in a
serial event loop. Supply a factory taking the model name and returning an
agex provider. A live provider can incur charges and receive workspace data.
Set spending and retry limits in the host before using one.

```python
from contextlib import closing

from agex.traces import AgexTraces
from nontainer import Store
from agex_lab.curator import Curator


def serve(polls, provider_factory):
    with Store("runs/curator", traces={"agex": AgexTraces()}) as store:
        curator = Curator(store, ["planner", "calendar"])
        with closing(curator.clock()) as clock:
            for now in polls:  # UTC Unix timestamps from the host
                for future in clock.tick(now=now):
                    print(future.result())
                curator.review(provider_factory)
```

Only a pending review with work left calls the factory. The default model
is `openai-responses:gpt-6-luna`. The host rechecks the directory once because
several fires can share one wake. It gives the reviewer pinned commands like
`ws-git worktree add --trace --since planner@PREVIOUS review/planner planner@CURRENT`.
The first review omits `--since`. Later ones inspect the `+` rows in
`review/planner/.trace/index.md`.

The reviewer edits `shared/memory/MEMORY.md` and lists the sessions it
successfully reviewed, including reviews with nothing to publish. The host
checks that each claimed session has a mounted trace at the selected commit
and saves only those cursors after a completed turn. A newer source commit
remains eligible. Failed or incomplete reviews can repeat. Edits can survive a
failed turn, so the instructions ask for small, deduplicated changes. A mounted
trace and the reviewer's report cannot establish the accuracy of the summary.

## Opt in from a reader

The curator's `shared/memory/ABOUT.md` makes the directory discoverable.
Include `.memory` in the reader's Commons audience, register the view at each
open and run this command once in the reader's terminal.

```sh
ws-watch add /commons/memory/MEMORY.md
```

The stable entry in `ws-watch.toml` is `.memory:shared/memory/MEMORY.md`.
The reader gets a preview on its next ordinary turn and a diff after a change.
The watch itself never starts a turn. To stop following it, run
`ws-watch rm .memory:shared/memory/MEMORY.md`.
