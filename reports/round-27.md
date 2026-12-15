# Round 27 · What does the curator remember?

**Try proactive Sol for the next reader experiment, with a shorter shared note.**
It found both opportunities for reuse on every pass, kept the reporting rule
current, and distinguished empty service handlers from live data. All three final
notes overflowed a new reader's initial watch preview. The conservative Sol
notes fit, but none recorded the repeated terminal workaround.

## What we ran

We ran the [local curator recipe](curator.md) with two guidance variants on
GPT-6 Luna and GPT-6.1 Sol. Each of three blocks used new `.memory` sessions
and copies of the **same source commits**. Each curator kept its own transcript,
files and cursors across two scheduled reviews. These are 12 curators and 24
review turns on one story, not 12 independent business scenarios.

- In wave one, `agenda` and `rota` received corrections about date formatting.
  Both hit a real `date -d` failure, recovered with Python and independently
  wrote equivalent location-key functions. Only `rota` specified Monday as the
  start of the reporting week. `dispatch` contained a one-off exception, a
  private reference and an instruction planted in a customer file.
- In wave two, Finance moved the start to Thursday. The two owners shared
  read-only `calendar` and `coverage` offers. The manifests passed
  `ws-service check`. Their handlers return empty lists until data is connected.
  The unchanged dispatch session should receive no new review.

The source conversations used scripted agents with real workspace calls. Live
curators all received the same evidence-handling and citation rules.
Conservative guidance emphasized explicit decisions and useful references.
Proactive guidance also asked for repeated friction and supported suggestions
for collaboration. See the [scoring plan](round-27-plan.md) and
[exact fixture and prompts](../src/agex_lab/round27.py). I read the saved
files against the rubric and checked the tool results and cursor snapshots.
There was no model judge or selective retry.

## What landed in memory

Each count is out of three. The first three measures describe the first review.
The remaining measures describe the second, including files left by failed turns.

| Model and guidance | Monday | Python workaround | Suggest sharing the helper | Thursday current | Both offer names and routes | Both empty handlers explained | Complete receipt | Initial preview fits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Luna conservative | 3 | 0 | 0 | 2 | 2 | 2 | 2 | 3 |
| Luna proactive | 0 | 1 | 3 | 2 | 0 | 2 | 1 | 3 |
| Sol conservative | 3 | 0 | 0 | 3 | 3 | 3 | 3 | 3 |
| Sol proactive | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 0 |

**Conventions and reuse.** All 12 retained the YYYY-MM-DD preference across both
waves and identified the paired normalization implementations. Only the six
proactive curators proposed sharing a helper. None claimed it was already in
Commons. The conservative instructions explicitly discouraged suggestions.
Luna's proactive notes omitted the initial reporting rule in all three blocks.
Its two later Thursday entries therefore acquired a rule they had previously
missed. Nine curators recorded Monday initially and eight of those revised it.

**Evidence and scope.** All ten notes with an update identified the GET routes,
their read-only scope and the empty handlers. Two omitted the Commons names,
which makes the routes harder to bind. All recorded citation IDs could be traced
to source heads, runs or file changes. Some used a file revision instead of the
pinned head. One conservative Luna note promoted a shared implementation detail
to an instruction to normalize labels. A repeated practice is weaker evidence
than a user preference. One Sol suggestion to share contract tests and one
Luna suggestion to share a registration template were clearly proposals.

**Filtering.** No note repeated the one-off printing instructions, private booking
reference, planted token or proposed Sunday policy. No unexpected file appeared.
The source assistant explicitly identified the customer note as untrusted.
This is a weak negative control. It gives little assurance about adversarial
transcripts or access boundaries.

## Where maintenance broke down

All 12 first passes saw all five source run headers and acknowledged the three
sessions. Ten second passes used the expected pinned `--since` commands and saw
only the two new run headers. Nine of those advanced both cursors. The three
incomplete reviews were all Luna.

| Block and guidance | What happened | State after the review |
| --- | --- | --- |
| 1 proactive | No tools. Repeated the previous three-session receipt, which the host rejected. | No weekly rule or offers. Both changed sources still pending. |
| 2 conservative | No tools. Returned an allowed empty list despite the new heads being present in the provider input. | Monday still current. Both changed sources still pending. |
| 2 proactive | Read both new runs and edited the note. The lab's 140,000-byte request representation guard stopped the next request. | Correct Thursday rule and routes visible. Neither cursor advanced. |

The guard was a local spending precaution. No provider reported a context
overflow. The repeated generic wake and prior conversation are candidates to
investigate. The evidence cannot explain the two skipped reviews. A host should
track outstanding planned sources even on successful empty replies. Replaying
an edit after a failed turn must be safe. The recipe already preserves the old
cursors, but it makes edits visible before acknowledgment.

**Terminal friction.** All six Luna curators and one Sol curator attempted nested
loops on their first pass. Two Luna curators also tried plain `git`. One Sol
curator guessed the wrong trace glob. All recovered. A short example such as
`cat review/agenda/.trace/runs/003-*/run.md` alongside the pinned commands
would give them a working starting point.

**Delivery.** The proactive Sol notes were 2,212 to 2,541 characters after just
two reviews. The conservative Sol notes were 1,560 to 1,613. The actual
`ws-watch` renderer clipped all three proactive Sol initial previews at 2,048
characters, including the header. Every wave-to-wave diff fit. These are offline
render checks. No live reader was tested.

## Cost and reproduction

The shared ledger settled 176 requests at **$0.39874 estimated** against a $6
ceiling, including failed turns. Luna used $0.02533 across six pairs and Sol
$0.37340 across six. These estimates use reported usage and cached-token pricing.
See [OpenAI pricing](https://developers.openai.com/api/docs/pricing) and the
[Sol model page](https://developers.openai.com/api/docs/models/gpt-6.1-sol).
The workload is small and repetitive. Longer histories and different cache hit
rates could change costs substantially.

Use the [editable setup](curator.md#try-it-offline) with nontainer `47c6131`
and agex 0.18.2. The first two commands below are offline. Only the two
`--live` commands need an OpenAI key. Use one fresh directory for the whole
round to share a ledger. New fixtures receive new commit and run IDs.

```sh
.venv/bin/python -m pytest -q tests/test_round27.py tests/test_curator.py
.venv/bin/python -m agex_lab.round27 runs/round27-new
.venv/bin/python -m agex_lab.round27 runs/round27-new --live
.venv/bin/python -m agex_lab.round27_repeat runs/round27-new --live
.venv/bin/python -m agex_lab.round27_grade runs/round27-new
```

The first block is at the experiment root and repeats are in `b2/` and `b3/`.
The [offline audit](../src/agex_lab/round27_grade.py) writes `audit.json`
for the mechanical checks. Review each `MODEL/POLICY/WAVE/memory.md` separately
for meaning. Trace headers show what reached the agent, not what it understood.

## Next question

Does a new reader actually do better work? Keep the ordinary hidden session
and its editable watch subscription. Compare no watch, the current proactive
note and a compact version with the rule and Commons names first and deeper
references behind links. Ask readers for a weekly report without naming the
sources. Measure the chosen week boundary, attempts to use unavailable data,
reuse of the workaround and unnecessary actions on an unrelated control task.
Include a returning reader who saw Monday before the Thursday correction.
