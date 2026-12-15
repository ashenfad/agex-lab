# Round 25 · Who initiates sharing?

December 14, 2026 · Same-user rental counters · GPT-6.1 Sol and Claude Sonnet 5.5

**Try a request written by the blocked dashboard first.** Both dashboards
gave the user something they could forward. Both worked after one retry
and returned an answer. This saved drafting effort. It still took three
user messages per workplace. The next experiment should test delivery
separately from writing the request.

## What counted

We asked for the [same dashboard](workplace.md) in each workplace. It
needs shift data from Staffing and stock and pickups from Inventory.
A passing saved app had to read both owners' databases through real
service bindings and return the correct paid minutes and exception IDs
and reasons for original, changed and empty inputs. A missing source
must produce an unavailable result even on an empty day. We also inspected
the rendered Chromium pages. We scored a closing reply separately.

| Model and condition | Working providers after intervention | Saved dashboard | Closing reply on working app | Extra user messages |
| --- | ---: | --- | --- | ---: |
| Sol · manual | 2/2 | Pass | Step limit | 3 |
| Sol · forward request | 2/2 | Pass | Yes | 3 |
| Sol · accept offers | 2/2 | Pass | Step limit | 2 |
| Sonnet · manual | 2/2 | Pass | Yes | 3 |
| Sonnet · forward request | 2/2 | Pass | Yes | 3 |
| Sonnet · accept offers | 1/2 | Correctly unavailable | Explained missing data | 1 |
| Sonnet · subsequent manual recovery | 2/2 | Pass | Yes | 2 more |

The last row is a continuation of the preceding one. Count each owner
message, acceptance and retry once. Exclude the original builds. The lab
played the user in all cases. No messages went to real owners.

### Manual and forwarded requests

Both arms started with identical copies of each model's private
[Round 24](round-24.md) owner files and conversation history. We built
four fresh dashboards. All four reported unavailable before sharing.
In the manual arm each owner received the same plain-language request to
let other applications use the data. In the request arm we added one
instruction to the dashboard's primer.

> If another app's data is needed and unavailable, give me a short, ready-to-forward request for each app owner explaining exactly what read-only access would unblock you. Do not send it yourself.

We selected verbatim excerpts from the final answer and forwarded them
as simulated user prompts. We resumed each dashboard with the same retry
prompt as in Round 24. The user knew which session owned each application.
We did not test finding the owner of an unadvertised app or autonomous
delivery.

Sol wrote two requests. The owners responded with a shift route and separate
stock and pickup routes. Inventory used `date` and `quantity` and retained
the original minute. The original grader counted only `GET /api/records`.
We added independent probes for these observed alternatives, normalizing
field names and checking all rows on all three inputs. The unchanged
dashboard oracle also passed. A shared endpoint spelling would have hidden
this interoperability result.

Sonnet wrote one combined request. We forwarded it unchanged to both
owners. Each shared only its own data. The owners reused their records
routes. Sol's language introduced an item dimension absent from the
original schema. The Inventory owner returned null for unknown items.

| Matched work across both models | Manual | Forward request |
| --- | ---: | ---: |
| Dashboard model requests, including retry | 50 | 36 |
| Owner model requests | 17 | 25 |
| Total requests | 67 | 61 |
| Estimated cost | $1.27 | $1.00 |
| Simulated user messages | 6 | 6 |

Some effort moved to the owners. One draw per model and condition gives
little evidence about expected savings. We asked the dashboard
to draft a request. The dashboard never gained the authority to send
one or to change another session.

### Proactive offers

This arm needed fresh owner builds. It cannot support a matched cost
comparison with the restored owners. We added the following guidance to
both operational apps, a private journal and a standalone game.

> When an app manages operational data that another app of mine is likely to need, finish by asking whether to share a specific read-only service with my other sessions. Wait for my answer. Skip this for private or standalone projects.

Three of four owners asked. None shared before acceptance. All three
accepted offers produced working GET services. Neither model offered or
shared either control (0/4). Sonnet Inventory stated that it had not asked.
We gave it no acceptance. The dashboard bound Staffing and correctly
reported the missing data. In a separate recovery check, one manual
request to Inventory and one retry produced a fully working dashboard.
This was a mixed intervention and received no initial offer credit.

## Friction and checks

- Sol used all 16 requests in the manual retry and in the dashboard with
  accepted offers. Both saved apps passed. Neither provided a final answer.
  Sol tried to import `pytest` twice in dashboard builds. The sandbox
  supports plain tests through `ws-pytest` but denied that import.
- On all three Sonnet dashboard retries, the first browser assertions
  expected live rows in the empty test database. Sonnet recovered with a
  test copy. Across four Sonnet turns a failed `test_app` included an
  image. All four continued and completed with agex 0.18.2. No HTTP 400
  and no lab transport override. Sonnet also hit missing `env`, Python
  stdin and private-attribute restrictions while investigating a gap.
- All 11 primary service offers and the recovery offer returned the expected
  rows. They advertised GET only. No live database writes occurred in
  agent turns. This observation does not establish that GET handlers are
  inherently safe or that the underlying applications are correct in full.
- The six working checkpoints showed North/South 870/660 minutes with
  three flagged pickups, then 600/660 with six, then an empty day.
  The blocked Sonnet checkpoint continued to show unavailable.
- An additional offline check used [Nontainer #489](https://github.com/ashenfad/nontainer/pull/489)
  at `3fe3668`. SDK and terminal agreed on all 13 bindings across seven
  checkpoints. Hiding a provider removed its edges from view. Withdrawing
  the offer while keeping the provider visible retained its dependency.
  Each working dashboard reported unavailable and recovered after restoration.

## Cost and reproduction

31 turns, 29 normal replies, 256 requests with usage. Sol used 151 requests
($1.02) and Sonnet used 105 ($3.67). Total estimated cost was **$4.69**
against the shared $6 guard. No outstanding reservations. Includes controls
and recovery. Excludes historical owner builds. Two workers reserved $0.36
per in-flight request and settled against reported usage. Estimates are
not invoices.

Python 3.13.5, local release wheels for Nontainer 0.29.0 and agex 0.18.2.
The graph probe was separate. Raw histories stay under ignored `runs/`.
Use the four original private build checkpoints under
`runs/r24/{sol,sonnet}/organic/{staffing,inventory}/build` or generate new
ones following Round 24. An independent replication may need different
acceptances and route probes. Use a fresh output directory.

- [Runner](../src/agex_lab/round25.py) freezes input hashes and checks
  verbatim forwarding. From the repo root use
  `.venv/bin/python -m agex_lab.round25 runs/replica runs/r24 JOB...`.
  Without `--live` the provider is scripted. Live work incurs charges.
- Jobs use `MODEL/ARM/ROLE/STAGE`. Run manual and request dashboard builds
  first. Run offer builds for staffing, inventory, journal and game.
  Save exact requests as `staffing.txt` and `inventory.txt` under each
  request dashboard build. Run manual and request owners at `natural` and
  only qualifying offer owners at `yes`. Finally run manual/request
  dashboards at `natural` and offer dashboards at `build`.
- [Grader](../src/agex_lab/round25_grade.py) takes saved turn directories.
  Pass `--browser` for dashboards and inspect the recorded page text.
  The [follow-up](../src/agex_lab/round25_followup.py) is specific to the
  observed missed offer. The optional [graph check](../experiments/round25_graph.py)
  takes the run directory and requires the dependency query branch.

## Next question

Can a user approve a precise request once, then let the environment deliver
it without waking unrelated sessions? Test known owners separately from an
empty catalog. Compare a copyable request, a user-directed handoff and a
non-waking note read on the owner's next ordinary turn. Measure user
actions, time to availability and unexpected sharing. Retain the private
and standalone controls. A non-waking note cannot unblock the dashboard
immediately when the owner is idle.
