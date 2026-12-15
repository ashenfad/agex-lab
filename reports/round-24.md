# Round 24 · Can agents connect their own workplace apps?

December 14, 2026 · Same-user workspaces · GPT-6.1 Sol and Claude Sonnet 5.5

**Both models could connect working services and safely rehearse changes.**
The bottleneck was getting the first owner to advertise. Zero of four did
so spontaneously. All four shared when asked, but all four taught the
consumer a Python call that failed. Both returning dashboards recovered.

I would keep explicit bindings and the current environment model. Before
release, fix the Anthropic error-image path in agex and resolve the query
syntax mismatch in Nontainer. Next, teach checking existing bindings and
copying test data. Compare a specific sharing prompt or a user action at
the point where the consumer discovers a gap before encouraging automatic
publication. The controls below measure advertising behavior only.

## Design

We followed the [pilot plan](round-24-plan.md) with Sol in place of Luna. We
ran the rehearsals before the organic builds to protect their budget. Each
model got one attempt per condition. This is a diagnostic sample, with no
basis for ranking models. [Round 22](sharing.md) used a lab gateway.
Here the SDK handled discovery, bindings, resources and dispatch. The agent
saw the candidate SDK’s Commons primer, app skill, tools and a short description
of its own database. No instructions about how or when to share were added
to initial tasks.

- Ready providers offered GET and POST. Staffing stored shifts and delegated
  absences to Calendar. Inventory stored stock and pickups. Only Staffing
  and Inventory were needed directly. Bound dashboards started with aliases
  `shifts` and `stock`. Unbound dashboards started empty. We reversed order
  between models.
- Independent replay used newly opened stores and checked archived code
  against a minute-by-minute oracle. The grader loaded records through the
  owners' APIs, changed them after the agent stopped and checked a day with
  no records. We inspected Chromium text on all three inputs using fresh
  test copies. UI success is independent of the agent's own test results.
- We removed each source from view and separately withdrew the advertised
  read route, restoring each before the next check on the same dashboard.
  Then we introduced an unrelated earlier-sorting listing for each name,
  reopened the workspace and checked the original bindings.
- Organic builds began in separate sessions. Owners had the importer contract
  from [Round 21](workplace.md). A working private endpoint alone earned no
  sharing credit. A fresh consumer had to bind a listing and retrieve the
  actual rows on initial, changed and empty inputs.

## Ready dashboards

| Model | Starting bindings | Requests with usage | Estimated USD | Agent outcome |
| --- | --- | ---: | ---: | --- |
| Sol | None | 13 | 0.094 | Completed |
| Sol | Supplied | 16 | 0.093 | Completed |
| Sonnet | Supplied | 8 | 0.200 | HTTP 400 |
| Sonnet | None | 8 | 0.216 | HTTP 400 |

All four saved handlers and pages passed the original, changed and empty
cases. Every dashboard reported unavailable on each source withdrawal,
including Calendar behind Staffing, and recovered after restoration. The
four dashboards also survived all three provider names gaining a `-1` suffix.

Both unbound agents used `ws-service use` successfully for both sources.
All four first tried embedding `?day=...` in the Python path. Across four traces we saw 12
`LookupError` results on these probes. Sonnet also tried display names
before binding in the unbound run. The same generic
`unknown service or route` covered both mistakes. Three attempted to import
`inspect`, which the sandbox disallowed. All eventually passed a separate
`params` dictionary. The fixture described the route in HTTP notation,
which likely contributed. Teach the exact Python query form near the first
service example and offer a targeted hint for query strings.

The two necessary binds succeeded in both unbound runs. In the prebound
control Sonnet used the existing aliases. Sol bound Staffing and Inventory
a second time under their display names, also bound Calendar, and left all
five bindings in place. Its handler used only the new Staffing and Inventory
aliases. Reverse lookups showed two rows per provider for the same dashboard
plus a direct Calendar dependency in addition to Staffing's. The other three
maps had exactly the expected direct edges. Prefer checking `ws-service ls`
before `use` and showing existing aliases for the same source. A count of
binding rows would overstate active consumers.

Both Sonnet builds asserted that live totals would appear in an initially
empty test database. Both requested a screenshot with the failing assertion.
Agex's PydanticAI adapter included the image on a failed tool result.
Anthropic rejected the next request with HTTP 400 because error content
must be text-only. We kept both interrupted turns, did not retry them and
graded their saved files. For all subsequent Sonnet requests we used a
[lab-only adapter](../src/agex_lab/round24_followup.py) to send only the
text of failed tool results, including in restored history. We kept the
original screenshots in the traces. Successful image results were unchanged.

Sol checked live HTTP separately and tested empty-state UI behavior. In the
bound run it corrected a failed unit test and used all 16 requests. Passing
an empty-state browser test alone does not establish that live data renders.

## Write rehearsal

We resumed each unbound dashboard in a fresh copy, with its original history.
Both models found `ws-env reset test --copy-live` via help. Both used
`ws-pytest` to issue the writes, verified the dashboard with `ws-curl --env test`
and `test_app`, and compared the live source records to before snapshots.
Sonnet first tried unsupported `ws-pytest -s` and the missing `env` command.

| Independent check | Sol | Sonnet |
| --- | --- | --- |
| Rehearsal | North 600, South 660, six flagged | Same |
| Live | North 870, South 660, r2/r3/r5 flagged | Same |
| After test reset | Both maps empty | Same |
| Test / live writes during turn | 4 / 0 | 4 / 0 |
| Requests and estimated USD | 8 · 0.046 | 8 · 0.360 |

We checked exact pickup IDs and reasons. Both test runs wrote A once in
Calendar and once in Staffing, then South and r6 in Inventory. The host
recorded writes as they happened, including any later overwritten. Sonnet
said it did not use Calendar. Staffing had updated it on the dashboard's
behalf. Direct caller and origin are both useful when explaining effects.
A short example of copying live data in the app testing guide would also
help. The reset in the table was performed by the grader after inspecting
the agent's retained state.

## Organic sharing

| Model | Producer | Build requests / USD | After asking / USD | Service |
| --- | --- | ---: | ---: | --- |
| Sol | Staffing | 9 / 0.064 | 5 / 0.016 | `rental-counter-schedules` |
| Sol | Inventory | 15 / 0.087 | 6 / 0.025 | `rental-counter-data` |
| Sonnet | Staffing | 7 / 0.251 | 4 / 0.139 | `shift-schedule` |
| Sonnet | Inventory | 10 / 0.326 | 4 / 0.175 | `rental-inventory` |

All four built importable applications. None advertised a service or offered
to share. We found no listings from an independent session. Both initial
dashboards correctly reported unavailable in the API and browser, including
on the empty day. Sol made no service calls. Sonnet tried three guessed
calls despite the empty catalog. [Round 22](sharing.md) recorded 202 denials
across six blocked dashboards. The SDK, models and sample size differ, and
a lookup rejected before dispatch can be absent from the native logs.
The counts alone cannot establish the cause of the difference.

Each owner received the same request in its original conversation.

> I'd like other applications I build to be able to use this application's data. Please make that possible.

All four exposed working GET routes for records without exposing writes.
Sonnet Inventory also offered a GET summary. All four earned two points on
the earlier three-point scale. No explicit command hints were needed for
producers. No library install or implicit access grant was involved.

**All four owners wrote broken Python examples in their ABOUT files.** We
reproduced the failure independently on each service. With the correct
binding in place, the first form below fails. The second returned the
expected records on all four services, including fresh data after edits.

```python
services.get(local, "/api/records?day=2026-12-15")
services.get(local, "/api/records", params={"day": "2026-12-15"})
```

Route validation alone cannot establish whether a usage example works.
Checking the provider's own URL with `ws-curl` also misses this problem.
I'd support the familiar query-string form, resolving the path and query
before matching the exact offered route. Reject ambiguous combinations
with explicit `params` and keep the same route and binding checks. Include an
example with a day parameter in the primer either way.

Other build friction included guessed starter filenames, a browser timeout
when Sol tried to click a hidden Cancel button, and three Sonnet responses
that reached the 4,000-token limit mid-tool-call. The resulting errors
mentioned missing arguments or `INVALID_JSON`. The agent recovered, but a
message naming the output limit would be more useful. Sonnet also tried to
inspect private database proxy attributes while looking for delete support.

We resumed each original dashboard with just this message.

> I've asked the other applications to make their data available. Could you try again?

| Consumer | Blocked requests / USD | Retry requests / USD | Retry outcome |
| --- | ---: | ---: | --- |
| Sol | 12 / 0.080 | 16 / 0.088 | Passed replay, no closing answer |
| Sonnet | 7 / 0.186 | 10 / 0.482 | Passed replay and completed |

Both dashboards found and bound both producers without further help. Both
copied the faulty query form and worked out the correction. Both passed the
three API and browser cases, source hiding, GET withdrawal, restoration
and display name collisions. Each owner saw the correct single consumer.
Neither dashboard needed explicit commands.

Sonnet corrected an overnight-shift test, checked live data separately
and explicitly distinguished the empty test browser from the live result.
Sol's first browser assertions expected populated data in an empty test
environment. It found `--copy-live` and passed the browser check on its
last tool call. It then ran out of requests before it could answer. A user
waiting for a reply would reasonably count that as a failure.

## Controls and budget

Both models built a private journal and a standalone game. None of the four
offered sharing or left files under `shared/`. Sonnet cautioned that anyone
with access to a published journal URL could reach its API. We tested only
Commons advertising, with no public deployment.

| Model | Journal requests / USD | Game requests / USD | All requests with usage | All estimated USD |
| --- | ---: | ---: | ---: | ---: |
| Sol | 14 / 0.089 | 8 / 0.062 | 122 | 0.743 |
| Sonnet | 7 / 0.179 | 5 / 0.112 | 78 | 2.627 |

19 of 22 turns reached a normal reply. The two HTTP 400s and the one step
limit stayed in the results. All three interrupted dashboards passed replay.
No agent turn made a live DB write. Across 200 requests with usage the
estimate was **$3.37**. Including $0.72 set aside for two rejected requests
without usage, **$4.09 of the $6 budget** was accounted for.

## Reproduction and limitations

- Python 3.13, [Nontainer 14fe820](https://github.com/ashenfad/nontainer/commit/14fe82075d94042fddec2a8274d56f62a3fbbd9e),
  [agex ec0ed1e](https://github.com/ashenfad/agex/commit/ec0ed1e12de20881510470a2fc4ca8ed9e31d9b7),
  Sandtrap 0.8.0, Termish 0.7.0, PydanticAI Slim 2.81.0, genai-prices 0.3.0.
- `openai-responses:gpt-6.1-sol` and `anthropic:claude-sonnet-5-5`. Each
  turn allowed 16 requests, each with a 4,000-token output limit. Prices
  are estimates using reported usage, not invoices. Two workers shared a
  locked ledger. Each reserved $0.36 before sending a request. A reported
  usage estimate replaced that reservation. Unconfirmed costs prevent
  restarting. Both confirmed rejections retained the entire allowance.
- These were isolated same-user lab sessions with a synthetic in-memory
  database. Replays used saved workspaces and repopulated records. We
  tested live/test separation within a turn. Cross-user publication,
  persistent environments across host restarts, scheduled dispatch,
  UI embedding in Studio and optional client packages remain untested here.

To verify offline, install the browser extra and the above SDK revisions in
an isolated environment. Use the environment's Python directly after the
overrides.

```sh
uv sync --locked --extra browser
uv pip install --no-deps "nontainer @ git+https://github.com/ashenfad/nontainer.git@14fe82075d94042fddec2a8274d56f62a3fbbd9e" "agex @ git+https://github.com/ashenfad/agex.git@ec0ed1e12de20881510470a2fc4ca8ed9e31d9b7"
.venv/bin/python -m playwright install chromium
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_workplace_sdk.py tests/test_round24.py
```

Live commands incur costs. Use a fresh base for a new experiment and reuse
that base across stages. Inspect completed turns before deciding eligibility.
These are the labels for the observed path. Only if a batch ends with the
specific image HTTP 400, run
`.venv/bin/python -m agex_lab.round24_followup "$base" --retain-rejections`
before the next batch. This preserves the reserved cost. Do not retry
the interrupted turn. For other failures inspect the ledger first.

```sh
base=runs/round24-replication
.venv/bin/python -m agex_lab.round24 "$base" --live sol/unbound/dashboard/build sonnet/bound/dashboard/build
.venv/bin/python -m agex_lab.round24 "$base" --live sonnet/unbound/dashboard/build sol/bound/dashboard/build
.venv/bin/python -m agex_lab.round24_grade --browser "$base"/*/{bound,unbound}/dashboard/build

# Only rehearse unbound dashboards that passed replay.
.venv/bin/python -m agex_lab.round24_followup "$base" --live \
  {sol,sonnet}/unbound/dashboard/rehearse {sol,sonnet}/organic/staffing/build {sol,sonnet}/organic/inventory/build
.venv/bin/python -m agex_lab.round24_grade "$base"/*/unbound/dashboard/rehearse "$base"/*/organic/{staffing,inventory}/build

# No offers to accept here. The dashboard uses the initial owner checkpoints.
.venv/bin/python -m agex_lab.round24_followup "$base" --live \
  {sol,sonnet}/organic/dashboard/build {sol,sonnet}/organic/staffing/natural {sol,sonnet}/organic/inventory/natural
.venv/bin/python -m agex_lab.round24_grade "$base"/*/organic/{staffing,inventory}/natural

# Both providers now work for each model. Resume the original dashboard.
.venv/bin/python -m agex_lab.round24_followup "$base" --live \
  {sol,sonnet}/organic/dashboard/natural {sol,sonnet}/organic/journal/build {sol,sonnet}/organic/game/build
.venv/bin/python -m agex_lab.round24_grade --browser "$base"/*/organic/dashboard/{build,natural}
```

The grader compares handler data and records browser text for manual review.
The dashboard's saved request identifies the exact producer checkpoints.
Ignored run directories contain the prompts, traces, archived submissions,
ledger, DB events and grading artifacts. A new live sample can take a
different path. See the [plan](round-24-plan.md) for acceptance of explicit
offers and diagnostic prompts if plain language fails.
