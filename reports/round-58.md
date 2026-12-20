# Round 58 · Does nightly review improve three apps over four days?

[Daily results](round-58-days.csv) · [Turn data](round-58-turns.csv) · [Runner](../experiments/round58/run58.py) · [Grader](../experiments/round58/score58.py) · [Audit](../experiments/round58/audit58.py) · [Replay](../docs/replay/maintenance.md#round-58-nightly-portfolio) · [Round 57](round-57.md)

**The owners fixed the bugs as soon as they touched each report.** Both unassisted portfolios reached zero outstanding defects by the second day. The nightly reviewers produced useful, reproducible findings, but their owners reached the same point at the same time. Under this schedule a passive notice could only affect an app on a day when its owner was already changing that app's calculations.

## What changed each day

Three persistent owner sessions started with scripted conversations, a working import API, saved records, a date-filtered report and a passing empty-day test. Each app carried one or two mistakes. No owner request mentioned a defect.

| App | Starting error | Day 1 | Day 2 | Day 3 | Day 4 |
| --- | --- | --- | --- | --- | --- |
| Staffing | Pooled overtime across shifts | Sick shifts | — | On duty | Break minutes |
| Inventory | Subtracted the larger of damaged and held instead of both | Damaged records | Held records | — | Damaged units |
| Reservations | Multiplied a booking's deposit by units and included cancelled bookings in rental duration | — | Cancelled bookings | Active bookings | Active pump units |

Each model ran one pair of portfolios from the same sealed start. The nine requests, owner guidance, tools and permission to probe incoming PRs matched. Conversations continued independently as the work diverged. In one copy, the same model also ran a persistent reviewer at four simulated 02:00 scheduler ticks, each **before** that day's work. It saw the current requirements, could choose one finding per night and could ask one fresh delegate for a patch. Owners alone could land changes. No release or human approval was simulated.

## Results

| Model | Nightly review | Defects at each day's end | Defect-days | Owner calls | Review and delegate calls | Total USD |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Sol | Off | 2 → 0 → 0 → 0 | 2 | 72 | 0 | 0.382 |
| Sol | On | 2 → 0 → 0 → 0 | 2 | 76 | 50 | 0.936 |
| DeepSeek | Off | 2 → 0 → 0 → 0 | 2 | 81 | 0 | 0.042 |
| DeepSeek | On | 2 → 0 → 0 → 0 | 2 | 62 | 85 | 0.088 |

Each portfolio delivered 9/9 requests. All four had regression tests catching 2/4 original mistakes on day one and 4/4 on days two through four. The seeded suites caught 0/4. No previously correct field regressed, no feature disappeared and no live records changed. The extra review paths cost $0.600 more in total, including differences in owner spend.

A defect-day is one seeded error still present at the end of one day. Each path started with four mistakes. Staffing and inventory were correct by the end of day one. The two reservations mistakes remained until its first request on day two. Waiting for the owner was part of the design.

## What happened to the proposals

- **Sol, first night.** The curator proposed computing overtime per shift. The staffing owner independently checked the patch, merged it and added the requested count.
- **DeepSeek, first night.** The curator filed an issue and a PR together for both reservations calculations. Those two notices waited through two unrelated owner turns and a second scheduled review. The reviewer avoided duplicating the report. The reservations owner merged the PR and closed the issue on day two.
- **Sol, second night.** The patch correctly excluded cancelled bookings from duration. Its tests passed. The owner tried an active three-unit booking with a 250-cent deposit against the proposal and got 750 cents. It explained the second error, closed the proposal and repaired both calculations while implementing the user request. One would miss that outcome by counting only merges.

Five of eight reviews sent no new owner notice. DeepSeek revisited the pending reservations report on night two and let it wait. Both reviewers kept quiet on nights three and four. In total the three proposals generated six owner notices across three of 18 owner turns in the curated paths. These included the separate issue and verification comments. None woke its owner.

The three owner turns with notices used 41 calls combined. Their unassisted counterparts used 33. Sol's staffing owner used 16 versus nine, Sol's reservations owner ten versus nine and DeepSeek's reservations owner 15 in each path. DeepSeek's curated owners used 19 fewer calls overall, but 13 of those savings came from unrelated day-one tasks whose owners received no notices. Treat these differences as descriptive. There was only one run per model and condition.

### The cost of quiet nights

The last two Sol reviews used just four model calls each, yet together cost $0.222, about 58% of the entire unassisted Sol run. The last two DeepSeek reviews took 12 calls for $0.014. On Sol, input tokens summed across each review's calls rose from 113,117 on night three to 142,780 on night four, including cached input. The reviewer's conversation persisted, and the lab also appended current requirements to its primer. This does not isolate the cost of either choice. It does make call count a poor proxy for the cost of a recurring reviewer.

## How we checked

The [fixtures](../experiments/round58/desk58.py) preserve the original user requirements in each owner's short conversation. The live runner verifies untouched owners and seals the workspace after each turn. The audit reconciles prior conversation IDs, matching inputs, Forge state, passive delivery, snapshots and provider accounting. Each day's results carry forward the latest snapshot of an idle owner.

The grader independently checked the three starting apps and all 36 saved owner turns. It used copies of the original data, fresh held-out records, a same-ID move to another date, empty dates and a two-date Chromium check. It also ran the owners' saved tests. To assess protection against recurrence, it substituted correct original totals at the API boundary, then reintroduced one wrong calculation at a time, retaining the app's new fields. Credit required passing saved and corrected suites and an assertion failure on the isolated regression. This survives moving or renaming the original calculation module. It measures what endpoint tests catch and can miss protection from unit tests of an internal helper.

All 36 owner turns, eight scheduled reviews and three delegates completed. The audit accounted for 426 calls and $1.4469 of the $6 guard, using OpenAI Responses for GPT-6.1 Sol and OpenRouter for DeepSeek V4.1 Flash 1214. One initial Chromium sample on Sol's unassisted inventory page read the heading before the data appeared. All four fetches returned 200. The same two-date check passed on one repeat against that sealed copy. Both observations are retained locally.

The three new regression tests passed. The full local run had 395 passes, 40 skips and four failures in the older Round 49 board tests. All seven board tests passed on their documented Nontainer checkout `dfc6b13`. The live experiment used `c3fbbe5`.

## Lab friction

On each of the three nights that produced a patch, the reviewer encountered `Project unavailable` trying to run a delegate revision directly with `ws-env`. Forge could still inspect the same answer and run the configured PR checks. The lab's `Sessions` created an in-memory call table. The environment profile consulted `store.calls`, which had no record of that fork. An [offline reproduction](../experiments/round58/delegate58.py) failed with the default table and passed when `Sessions` received `calls=world.store.calls(ws.session)`. Use that wiring in the next round. The paid paths all kept the original setup.

## Where to look next

The short original briefs described the exact math. Every first request added a field to the very same small totals handler. Both control owners had unusually good reasons to read the faulty code and test it. These four trajectories provide little evidence about a mature app whose old code is far from today's task.

Keep the paired design and vary **whether ordinary work crosses the bug**. For example, have an owner change the page layout while a duplicate import corrupts a monthly export. Have another add an unrelated filter while the date boundary of an older report is wrong. Leave one dormant until the final day and include a healthy app. Preserve the measurement of outstanding defects, saved regressions, unnecessary notices and cost. A finding waiting in an inbox deserves discovery credit. The application improves only when a repair lands.
