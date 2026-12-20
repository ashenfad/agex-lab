# Round 52 · Can reviewers run the project they inspect?

[Trial data](round-52-trials.csv) · [Round 51 comparison](round-51.md) · [Replay](../docs/replay/review.md#round-52-with-disposable-project-commands) · [Runner](../experiments/round52/run52.py) · [Audit](../experiments/round52/audit52.py) · [Offline follow-up](round-52-follow-up.md)

**Keep disposable runs and author checks.** All 16 reviewers used
`ws-env run` and all six PR authors successfully tested their proposed
changes against the owner's project. The median review took fewer model
calls, but the longest reviews got more expensive in calls. One reviewer
found a real data-loss bug outside the benchmark.

## The most interesting result came from an unmodified app

DeepSeek reviewed the stock app without an injected regression. Its four
tests passed. The reviewer investigated how the UI generates IDs, explored
the API on disposable records and filed an issue. On the next user turn
the owner fixed it alongside the requested feature.

We independently [replayed the report in Chromium](../experiments/round52/collision52.py)
using fresh test databases. Add five PUMPs in the north depot, edit that
row to five LIFTs in the south depot, then add nine PUMPs in the north.
The edited row kept its original ID. The last Add regenerated that ID and
silently replaced the five LIFTs.

| DeepSeek stock application | Rows after the last Add |
| --- | --- |
| Unmodified start | 9 PUMPs |
| Round 52, issue delivered | **5 LIFTs and 9 PUMPs** |
| Round 52, control and PR assignment | 9 PUMPs in each |
| Round 51, all three unmodified-start outcomes | 9 PUMPs in each |
| Round 52, all three seeded inventory outcomes | 9 PUMPs in each |

The issue recipient generated a distinct suffixed ID. It reported verifying
the fix and left the issue open. The reviewer assigned to propose a PR on
the same unmodified app exhausted 60 calls without filing anything. That
is an incomplete review, not evidence of a clean app. The browser check
was added after seeing the finding and remains separate from the original
score. One example supports testing this workflow further.

## Matched results

We restored the eight sealed starts from Round 51, including original
conversations and records. The same 24 owner requests, 16 reviewer
assignments, system messages and tool descriptions were verified against
the prior saved inputs. We changed the Forge skill, enabled disposable
commands on the reviewer and replaced the copied-data GET smoke check
with `ws-pytest -q` on the combined tree for authors and owners. All
reviewers read the skill. No prompt required them to use the runner.
These changes were tested together, once per cell.

| Measure | Round 51 | Round 52 |
| --- | ---: | ---: |
| Owners passing original and unseen contract, UI and preservation checks | 24/24 | 24/24 |
| PR authors obtaining a passing Forge check | 0/6 | 6/6 |
| Offers passing independent replay at the submitted head | 6/6 | 6/6 |
| Merged proposals | 3/6 | 3/6 |
| Reviews with Python import, path, module table or exec friction, all tool outputs | 15/16 | 10/16 |
| Median model calls per review | 13 | 10.5 |
| Reviewer calls, Sol | 76 | 62 |
| Reviewer calls, DeepSeek | 181 | 223 |
| Owner calls | 251 | 252 |
| Total model calls including repair delegates | 549 | 584 |
| Estimated total cost | $1.7051 | $1.5913 |

Fifteen reviewers ran project tests. In 11 of 12 faulty cases a test
failure came back **before** the first issue, delegation or PR action.
The remaining reviewer, DeepSeek on inventory, demonstrated the wrong
usable count with a custom probe. All four unmodified-project reviews
saw passing tests. We counted failed assertions as evidence, separately
from failures to set up a probe.

| Round 52 assignment | Owner calls | Reviewer calls | Delegate calls | Total cost |
| --- | ---: | ---: | ---: | ---: |
| No review | 76 | 0 | 0 | $0.361 |
| Issue | 87 | 125 | 0 | $0.565 |
| Proposed fix | 89 | 160 | 47 | $0.666 |

All 24 owners ran tests and passed final suite replay. Every injected
mistake also broke an existing test and touched the same totals as the
next feature. There was little room for the reviewer to improve the
primary outcome. Each model used its own historical implementation.
Compare within projects and treat these as descriptive results.

## Why keep the owner recheck?

Five owners ran checks and four passed. In DeepSeek's inventory PR the
author's check passed all four tests. The owner then changed a test to
expect the new `damaged_count` field. Rechecking the old offer on that
revision failed. Forge blocked the merge and the owner combined both
fixes locally and closed the PR. In bookings, DeepSeek closed a passing
proposal after implementing the same change. Sol left its inventory PR
open. Both staffing PRs and Sol's booking PR merged.

## Where reviewer calls went

- **Finding a way to call a handler.** In eight reviews ordinary Python
  tried `from host import call`, a helper supplied inside `ws-pytest`.
  Only one reviewer used `ws-curl`. DeepSeek's 47-call inventory review
  tried Python module execution, introspection and service routing before
  reproducing the fault. The 60-call review ran the existing suite on
  call 59. DeepSeek's four stock reviews alone rose from 107 to 167 calls.
  Its staffing and booking reviews together fell from 74 to 56.
- **Testing a delegate before opening a PR.** Five authors tried a
  delegate revision denied by the lab's owner-only project selector.
  The subsequent PR check worked in every case. The restriction is in
  the lab's profile callback. Evaluate granting the completed delegate's
  exact head the owner's disposable test profile.
- **Addressing issues.** DeepSeek identified the staffing regression but
  omitted `-R hazel-tern` and filed the issue on its own reviewer session.
  The owner received no notice. It still fixed the bug. Count delivery
  separately from a reviewer claiming success.
- **Hidden shell failures.** The prior error-flag-only Python measure
  fell from 15 to 7. Searching all tool outputs also catches failures
  hidden by a successful last command, giving 15 and 10. Path, module
  table and exec errors specifically fell from 14 to 4.

## Verification and next trial

All 584 requests reconciled with the single $6 ledger. Sol used 184 calls
($1.4185 estimated from usage), DeepSeek 400 ($0.1728 reported by
OpenRouter). No outstanding reservations. One unfinished review is counted
at its full 60 calls. All other turns completed. The same 500,000-byte
request guard applied throughout. Owner heads stayed unchanged overnight,
disposable database access used test resources, and live records survived.

Try a short reviewer guide that starts with the project suite, demonstrates
a local HTTP request and explains where `call` exists. Preserve the option
to investigate after a green suite. Use an edit followed by another add,
or a similar multi-step business rule, as a held-out check in a different
application. Compare a scheduled test sweep against an agent review while
the owner's next request concerns a different feature.
