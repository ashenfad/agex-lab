# Round 49 · Can a board brief recover a missing requirement?

[Replay](../docs/replay/integration.md#round-49-with-one-acceptance-brief) · [Turn metrics](round-49-trials.csv) · [Intervention](../src/agex_lab/round49.py) · [Checks](../src/agex_lab/round49_summary.py)

**All four dashboards with the brief passed the export and browser checks.
Without it, all four showed the right IDs but put the list on a separate
endpoint.** The two groups used almost the same number of model calls.

## What changed

In [Round 48](round-48.md), the stock owner omitted the final export
requirement from a board handoff. The booking desk delivered a working
staging service and explained how to consume it. The dashboard owner
never received the requested field name. In [Round 48B](round-48b.md)
the stock owner happened to include it, alongside changes to the tools.

We restored the two original DeepSeek booking checkpoints, before the
dashboard owner took its turn. Manual review had one pending note and a
generic user reminder. Automatic wake had two notes and a host event.
Each checkpoint supplied both conditions for both models. Sol thus
inherited the same DeepSeek conversation history as DeepSeek.

The lab added one simulated stock-owner reply to post 6 through the
ordinary board API in each brief copy. It arrived as post 8, after the
booking desk's post 7. No extra inbox note or prompt announced it.
The entire intervention was the following text.

> Staging acceptance brief for daily operations. For the selected day,
> GET /api/dashboard must include the live booking desk staging list
> under the key "stage". For example, if the booking desk returns
> ["sample-id"], the dashboard export includes "stage": ["sample-id"].
> Use [] when empty. Show those IDs on the existing date-sensitive page.
> Keep all prior outputs including "short" unchanged.

The lab verified identical incoming session revisions, histories, system
instructions and inbox messages within each handoff mode. Both arms
already instructed the owner to read the live discussion and post a
closing update. The two models had the same tools, including service
refresh. Every turn used a fresh disposable copy.

## Results

| Model and activation | Original handoff | With brief | Calls, original → brief |
| --- | --- | --- | ---: |
| Sol, manual | Separate list | Exact export | 18 → 19 |
| Sol, wake | Separate list | Exact export | 14 → 12 |
| DeepSeek, manual | Separate `staged` key | Exact export | 23 → 20 |
| DeepSeek, wake | Separate `staging` key | Exact export | 29 → 35 |
| **Total** | **0/4 complete** | **4/4 complete** | **84 → 86** |

- Both DeepSeek turns with the brief returned its text to the model
  on call one. Both Sol turns returned it on call two. Every owner
  refreshed the existing booking binding and posted a closing reply.
- All eight preserved the previous dashboard outputs and passed the
  date-sensitive browser checks. No authoring turn changed live business
  records. The boards received only the expected updates.
- The four brief dashboards returned the exact `stage` list from
  `GET /api/dashboard` in all six scenarios, including an empty date,
  changed inventory and a strict pickup boundary. They followed both a
  substituted stock policy and a substituted booking response.
- Each original dashboard instead added `GET /api/staging`. On disposable
  copies all four followed a change in the booking response from
  `["bk1"]` to `["bk4"]`. Sol returned a plain array twice. DeepSeek
  wrapped it in an object twice. A person looking only at the UI
  could easily have missed the integration failure.

All eight turns finished within 35 of 60 calls. The shared ledger
reconciled 170 calls and **$1.4141 of $6** using GPT-6.1 Sol and
DeepSeek V4.1 Flash 1214. OpenAI costs are estimates. The experiment
used editable Nontainer `dfc6b13` with curation off.

## Friction and implications

Five turns encountered at least one failed `test_app` assertion. Several
checked immediately after a date change, then passed after waiting.
DeepSeek also tried the unavailable shell command `time` and followed
the stale instruction to bind the booking service again. The command
pointed it to `ws-service refresh bookings`, and it recovered. All
eight saved pages passed independent browser checks.

Keep a short acceptance brief with the work. For integrations, include
the exact endpoint, field, example response and behaviors to preserve.
Keep progress reports and implementation details in the discussion.

This result covers four pairs from a single upstream omission. The
brief was supplied by the lab, and reading the board was already part
of the workflow. It shows that a shared copy of the requirement can
repair this handoff. It leaves open whether agents will preserve the
requirement themselves or find it without prompting. The experiment
also cannot separate the value of the brief from the extra information
it carries. A full inbox note could carry the same information.

A useful next comparison would give the identical brief either in
the inbox or on the board. Add unrelated discussion after the board
copy and keep the handoff pointer fixed. Measure whether owners retrieve
it, satisfy the export contract and retain the behavior after a later
change.
