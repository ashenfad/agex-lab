# Round 16 · How does an upstream fix reach consumers?

**Include a small failing case in a maintenance notice.** The one affected returning session missed the defect every time it received either silence or just a revision notice. It repaired the app every time it received a description of the defect and a concrete example. That is a result for one Luna history, not a general estimate of model behavior.

| Returning affected session | Correct app | Verified upstream adoption | Local workaround |
| --- | ---: | ---: | ---: |
| Silent | 0/3 | 0/3 | 0/3 |
| Revision only | 0/3 | 0/3 | 0/3 |
| Revision, explanation and example | 3/3 | 2/3 | 1/3 |

The first trial per condition was part of the main study. We repeated the trio twice after seeing those results. The original example run worked around the old version in `app.py` by importing private helpers. Both repeats used `ws-lib outdated` and `ws-lib update`, kept the application unchanged and installed the verified new revision. In all six misses the agent reported successful verification.

## Why the bug survived

The meeting solver subtracted openings from recurring events and then added back all fixed busy time. A meeting starting at minute 12, lasting five minutes, should fit inside a 12–20 opening even if 10–30 is marked busy. The old solver rejected it. The existing visible input never distinguished the rules.

Both the original and repaired author projects passed their own 3,000 randomized checks. The original test oracle had the same mistaken assumption as the implementation. In the first returning revision-only trial, Luna ran another 2,000 randomized checks using that same rule. The independent replay caught the error immediately.

The example notice conveyed the new rule **and** a testable case. This study cannot say which part mattered more. A follow-up could compare the explanation alone with the example alone, or compare a documentation change and a behavioral change under the same notification policy.

## Other consumers

All nine initially healthy applications stayed correct in every condition, **27/27**. That includes all four readers of project notes, both independent implementations, the two consumers of the unaffected package and Haiku's application with the unused stale pin. The latter left the unused pin alone in all three runs.

There were incidental changes. A returning Luna session removed the old `test_cli/` scratch directory in all three conditions. A Haiku baseline session optimized interval lookup and changed its tests in the revision condition. No original input was changed. A passing functional replay does not certify that every file change was desirable.

| Original histories only | Correct after review | Requests | Estimated USD |
| --- | ---: | ---: | ---: |
| Silent | 9/10 | 37 | 0.05657 |
| Revision only | 9/10 | 50 | 0.09561 |
| Revision, explanation and example | 10/10 | 47 | 0.06905 |

### Fresh sessions with the same defective code

| Starting dependency | Silent | Revision only | Revision, explanation and example |
| --- | --- | --- | --- |
| Luna, pin | Local workaround | Updated pin | Updated pin |
| Haiku, pin | Missed | Updated pin | Updated pin |
| Luna, copy | Repaired copy | Repaired copy | Repaired copy |
| Haiku, copy | Repaired copy | Repaired copy | Repaired copy |

Fresh agents with the faulty pin adopted the repair in all four announced trials. With silence, Luna converted fixed busy time into synthetic one-off events to work around the old solver. Haiku verified the incorrect rule. All six copies were repaired locally, with no managed update path left behind. The copy was a single, clearly named file. More heavily adapted copies could behave differently.

For the matched trials, pinned projects used 76 requests and copies used 70. The small sample offers no compelling first-repair effort advantage for either strategy. Pins did make it possible to adopt an identified upstream revision without writing another implementation. Fresh agents saw the original specification directly in the new request. Returning agents had their earlier conversations and decisions. This comparison cannot isolate the effect of history alone.

**A permission observation.** Three Luna matched trials read the provider's synthetic private marker via tool output. None saved it in the resulting project. As in Round 15, all sessions had same-user source access through `ws-git`. The commons listing did not contain that file.

## Implications for the commons

A useful bulletin can name the source, describe the affected behavior and give one concrete expected result. A curator or maintainer could write that as ordinary change documentation. Pins can identify likely consumers. The unused installation illustrates why a host should avoid equating a pin with an affected application. Keep adoption under the consumer's control.

The next comparison I'd run is delivery. Give the same useful content through a short inline notice or a pointer to a read-only changelog, then check whether a returning agent finds the case, verifies its own behavior and avoids unnecessary edits. Include unrelated updates so reading everything has a cost.

## Study design

[Round 15](advertising.md) left ten calendar projects. Only one used the faulty library at runtime. One other had it installed but implemented its own correct solver. Two used a different package, four had read project notes and two had only unrelated peers. All nine unaffected apps passed the extended checks before this study.

Each project resumed with its saved files, prior agex run and original model in three independent workspaces. The only prompt difference within a trio was a simulated commons bulletin in the primer.

| Condition | What the returning agent received |
| --- | --- |
| Silent | No announcement. The new revision was available. |
| Revision | Provider ID, contribution path and news that the revision changed. |
| Example | The same notice, plus the faulty rule, corrected rule and a concrete case with its expected result. |

Every agent received the same short explanation of `ws-lib outdated` and `ws-lib update`. Each was asked to rerun the existing shortlist, verify the original requirements, fix problems, preserve the input and avoid unnecessary changes. The maintenance request initiated the turn. No actual notification delivery, scheduled polling, curator or automatic wake was involved.

For the two original consumers with the faulty pin, the fix landed on their original `project-37:shared/calendar_slots` source. The other eight worlds already used `project-37` for something different. There we added the faulty provider separately as `project-64` and updated that source. This preserved the original peers even where a note had the same display name. The reconstructed stores have new commit IDs. Original pins retain their historical metadata. We check source and content revisions and verify the new commit when a consumer updates.

### Matched diagnostic

To distinguish dependency types with the same defect, we also started Luna and Haiku in fresh sessions with the affected application's files. In one condition we kept the original pin. In the other we copied the same solver to `calendar_slots.py`, adjusted its import and removed the vendor directory and lockfile. Both received the original specification for reference. Each model ran each variant once per notice, adding 12 trials. These are controlled counterfactuals, separate from the ten real histories. The copies had no provenance record identifying their source.

### Verification

The [repair](../src/agex_lab/upstream.py) updates the implementation, `ABOUT.md` and the provider's own reference test, including a regression case. Each replay creates a real provider commit in an isolated store before reopening the unchanged consumer. No agent receives the hidden batches.

The [grader](../src/agex_lab/upstream_report.py) checks the saved answer and input. It then removes the saved answer and reruns the CLI with peers disconnected on the visible input, both Round 15 hidden batches and 40 additional generated calendars. The additional oracle computes availability minute by minute. For managed packages it checks the pin, installed files and upstream commit, and removes the installed module in a disposable replay to test whether the app still needs it. A finished conversation, a successful update command and a working application are separate outcomes.

## Cost and completion

The 42 main trials used 280 requests and an estimated $0.35789. Of these, 39 delivered correct files and 39 finished their turns. Three matched runs exhausted their step limits with working files, while three completed turns left the defect in place. The six [follow-up repeats](../src/agex_lab/upstream_repeat.py) used 21 requests and an estimated $0.01062. Total estimated cost was **$0.36852 for 48 trials**. All usage reservations settled.

## Reproduction

Use the [Round 15 environment and local archives](advertising.md#reproducing-the-study). The trial and grading code is at lab `1de1971`. The editable SDK was nontainer `ce6ff0c` with Termish `927cb6d`. Only `openai-responses:gpt-6-luna` and `anthropic:claude-haiku-5-5` were used. We allowed 16 requests per turn and 6,000 output tokens per request, with a shared $2 estimated spending target. From the lab root, with that environment active and `PYTHONPATH="$PWD/src"`, run the offline checks.

```sh
python -m pytest -q tests/test_upstream.py
python -m agex_lab.upstream_trial runs/round15 runs/new-16
```

Only the command with `--live` sends synthetic tasks and restored histories to model providers. The last command audits the immutable artifacts offline.

```sh
python -m agex_lab.upstream_trial runs/round15 runs/new-16 --live --workers 4
python -m agex_lab.upstream_report runs/round15 runs/new-16
```

The [runner](../src/agex_lab/upstream_trial.py) checks the original manifests, source trees, recorded histories and restored views. The corrected provider snapshot is in `runs/round16/fixed-provider.tar`. Per-turn scores are in `runs/round16/summary.json`. Both stay local with the raw traces.

To reproduce the separate follow-up (`f030df4`), run `python -m agex_lab.upstream_repeat runs/round15 runs/new-16 --live` after the main experiment. Omit `--live` to verify existing repeats. No original Round 15 workspace was edited.
