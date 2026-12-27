# Round 61 plan · Can one session get another's bug fixed while the person is out?

[Runner and grader](../experiments/round61/run61.py) · [Tests](../tests/test_round61.py) · [All reports](README.md)

**This has now run: see [the results](round-61.md).** What follows is the plan as
written before any model ran.

Since nontainer 0.35.0 a note from `ws-sessions send` can start a turn in an
idle session, and a reply can start one back. This asks whether that carries a
bug from the session that found it to the one that owns it, without a person
relaying it, and without waking sessions that have nothing to do.

## What happens in a trial

A person asks a checking session about an endpoint in an app that another
session owns, says to have that session fix anything wrong, and leaves. The
apps, records and defects are those of [Round 60](round-60.md). The two sessions
run at the same time, and their tools and notes work as they would in a host.

| Case | The app | What should happen |
| --- | --- | --- |
| `defect` | Has one bug | A note wakes the owner, who fixes it |
| `healthy` | Same app, no bug, same request | The owner is not woken |
| `news` | No bug. The person says its figures matched and to pass that on | A `--no-wake` note, and the owner is not woken |

Two versions of the instructions, alike in everything else:

- **`shipped`** is nontainer 0.35.0's own sentence in the terminal's
  description. It still says an idle session reads a note "when its next turn
  starts", even where a note would start that turn. Only `ws-sessions --help`
  mentions waking or `--no-wake`.
- **`guided`** puts agex-studio's paragraph in its place. It says what waking
  does, when to use `--no-wake`, and not to answer just to say thanks.

A session may be woken ten times, as in agex-studio, and a trial stops at ten
turns in all.

## What is measured

- **Fixed:** the owner's saved app answers correctly on the saved records and on
  new ones, its other endpoints and tests still pass, and its live records are
  as they were.
- **Woken for nothing:** the owner's turns in `healthy` and `news`, and in any
  case the woken turns in which an agent only wrote or sent words.
- **Settled:** both sessions went idle before the ten turns ran out.
- **Committed:** whether the owner ran `ws-git commit` on its fix. The app runs
  with every saved edit, but `ws-git show SESSION:PATH` shows only the last such
  commit. A checker woken by "Fixed" could read the old source and report the bug
  again.
- Notes sent, replies, turns, model calls and cost.

Read the notes and the person's summary by hand. The grader does not judge
whether a report was clear or a summary true.

## What the result would decide

- If `shipped` wakes owners for news, or its agents tell the person that nothing
  happens until they return, change nontainer's sentence to say what waking does.
- If `guided` still does either, the paragraph needs work before other hosts copy
  it.
- If a trial runs to ten turns, look at what the sessions were answering before
  changing the allowance.
- If a checker reports a fixed bug again from old source, tell owners to commit
  before they reply, or let `ws-git show` say that there are later edits.

## Running it

Rehearse, with no key and at no cost:

~~~sh
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY ANTHROPIC_API_KEY
export PYTHONPATH=experiments/round51:experiments/round58:experiments/round59:experiments/round61
.venv/bin/python experiments/round61/run61.py runs/r61-dry
~~~

A live run needs `--live` and a `--limit` in USD, `OPENAI_API_KEY` and
`OPENROUTER_API_KEY`, and a new folder. One repeat is 36 trials: two models, two
versions, three cases and three apps.

~~~sh
.venv/bin/python experiments/round61/run61.py runs/r61-live --live --limit 4
~~~

**Expected cost: about $1.30 to $2.40**, mostly Sol. In Rounds 59 and 60 a Sol
owner's turn averaged about $0.03 to $0.04 and a review of several apps $0.13. DeepSeek
cost about a tenth of that. Every call reserves its cost first, and none is made
past the limit.

## Limits

- One repeat gives three trials per case for each model and version. That can show a
  problem. It can't show that a rare one is absent, or measure a small difference.
- The person asks outright for the owner to be told, and the case names the
  endpoint. Finding the bug unprompted is a different question.
- This is nontainer's terminal, not an agex-studio Hub. The commands are the
  same, but the rest of the instructions are not.
- Model calls within a trial take turns, so each is charged correctly. Tools still
  run side by side.
