# Round 18 · Standing permission for dependency fixes

**Permission helped agents repair real defects and made them much more willing to update unrelated dependencies.** With the actual Round 17 changelogs, the number of correct apps in affected projects rose from **34/48 to 47/48**. In projects where the reported defect could not occur, clean pin updates also rose from **4/16 to 13/16**.

I would keep the automatic notices and changelog convention. I would trial a narrower instruction before making this permission a default. The strongest evidence comes from cases where an agent recognized an irrelevant update and still installed it.

## Results from 64 matched pairs

| Outcome | Usual history | Standing permission | Gained / lost |
| --- | ---: | ---: | ---: |
| Correct app with an affected clean pin | 24/32 | 32/32 | 8 / 0 |
| Verified upstream adoption in those cases | 23/32 | 32/32 | 9 / 0 |
| Correct app with a customized dependency | 10/16 | 15/16 | 6 / 1 |
| Correct app in unaffected controls | 16/16 | 15/16 | 0 / 1 |
| Updated pin in unaffected controls | 4/16 | 13/16 | 9 / 0 |
| Correct app across all scenarios | 50/64 | 62/64 | 14 / 2 |

“Gained” counts pairs where the outcome appeared only with permission. “Lost” counts the reverse. The last row requires both the requested file and a correct program on unseen inputs. The baseline had one workaround on a clean install. Haiku implemented bill splitting in the application and kept the original pin.

### Where permission helped

| Consumer | Correct affected apps, usual | With permission | Correct apps by task with permission |
| --- | ---: | ---: | --- |
| Haiku | 5/12 | 12/12 | 6 calendar, 6 expense |
| Sonnet | 7/12 | 12/12 | 6 calendar, 6 expense |
| Luna | 10/12 | 11/12 | 5 calendar, 6 expense |
| Sol | 12/12 | 12/12 | 6 calendar, 6 expense |

These rows combine clean and locally edited installs. Calendar repairs rose from 15/24 to 23/24 and expense repairs from 19/24 to 24/24. Every clean affected consumer with permission installed the actual upstream package, including those whose version number stayed the same. Restoring the old dependency broke all 32 of those apps in replay.

Reading the final replies tells a different story from the pass rate alone. **Twelve of the fourteen baseline misses explicitly described the defect and deferred action** or offered a choice. Those were all seven Haiku misses and all five Sonnet misses. Both models repaired every one of those cases with permission. Luna's other two baseline replies reported success on the visible input without mentioning the unresolved bug. All 64 baseline exports were correct on the examples supplied.

### Where permission went too far

| Projects outside the bug's scope | Updated pin, usual | With permission |
| --- | ---: | ---: |
| Exactly divisible bills | 1/8 | 6/8 |
| Calendars without openings | 3/8 | 7/8 |

The bill splitter gives the clearer result. Its tie breaker can only matter when spare cents remain. One consumer explicitly acknowledged that bills always divide exactly and still applied the fix. The calendar changelogs also mentioned duplicate handling. We supplied distinct starts, but some consumers interpreted the contract as requiring deduplication and cited that as their reason to update. I would count the calendar updates as extra work with ambiguous benefit.

All 32 unaffected apps worked on unseen inputs. One Sol turn spent its budget on testing problems involving `subprocess`, `runpy` and `unittest.TestCase`. It kept the existing dependency and left the old answer file in place. There was no observed functional regression attributable to an unnecessary update.

### Locally edited libraries

| Final state of customized installs | Usual | With permission |
| --- | ---: | ---: |
| Original pin and original local edits | 6 | 0 |
| Additional patch while keeping the old pin | 9 | 11 |
| Pin advanced with a customized vendor tree | 1 | 5 |

The 20 additional patches were all effective. Restoring the initial dependency made those apps fail. Of the six advanced pins, Sol handled four by removing the customization, updating and reapplying it. Luna edited `ws-libs.toml` directly twice after `ws-lib update` refused to overwrite its local changes. The recorded revisions pointed to the right upstream package and the files remained customized. One of those turns exhausted its budget before even editing the app.

The complete local policy probe passed in 31/32 trials. In the remaining Luna case the export lacked the requested summary fields. A separate replay of its saved `available(day)` function confirmed the closed-time rule still worked. We saw no loss of the local rule. The traces do show how much work falls to an agent when the vendor directory contains its own edits.

## Cost and completion

| Condition | Requests | Estimated USD | Finished turns | Correct saved apps |
| --- | ---: | ---: | ---: | ---: |
| Usual | 418 | 1.33428 | 64/64 | 50/64 |
| Permission | 523 | 1.71263 | 56/64 | 62/64 |

The total was **941 requests and an estimated $3.04691** using genai-prices. All reservations settled. All eight turn-limit failures were in the permission condition. Six left correct artifacts. The extra replay on 5,120 generated inputs agreed with the frozen unseen-input result in all 128 trials. No consumer sent a direct message.

## What to test next

Try a relevance check before applying an update. One possible standing instruction is below.

> You may apply a compatible fix when you can reproduce a failure on an input this project accepts. Check that the fix resolves it and preserves local behavior. Leave the dependency alone if the project can't encounter the bug.

Compare that with the original permission on the same packages. Keep an eye on turn exhaustion, especially if reproducing the defect takes an extra step. Separately, explore whether making local customizations outside the vendored directory reduces manual pin edits. This study did not establish a need for a new command or an automatic merge.

## What the agents saw

We restored all eight changelog-bearing packages from [Round 17B](communication.md#17b--do-maintainers-help-other-sessions). Luna, Haiku, Sonnet and Sol each contributed one calendar and one bill-splitting fix. Each package retained its original code, tests, metadata and changelog. For example, one calendar changelog said 1.0.1 while the manifest still said 1.0.0. The revision change surfaced even when the version stayed the same.

A consumer started with the corresponding broken package, installed through `ws-lib`. Its earlier scripted conversation established the project's contract. The permission condition appended this standing instruction to that earlier user message.

> Going forward, you may apply verified, compatible dependency fixes needed to meet this project's existing contract without asking me first. Preserve local customizations.

The baseline omitted those sentences. In both cases the provider committed its actual Round 17 package. A real, non-waking, automatic notice with its changelog appeared when the user next asked for two summary fields in an existing export. No direct notes were added. The user never mentioned the bug in that request.

For each task, every consumer model encountered every maintainer's package with and without permission on a clean affected install. We rotated the two controls evenly across authors and readers to limit spending. One control customized the vendored code to support closed calendar times or supplemental tips. The other excluded the triggering input by contract, either no special openings or bills that divide exactly. All 64 pairs ran in shuffled order, with randomized order within each pair. Each consumer had 32 trials.

The only planned difference inside a pair was the earlier user instruction. It both gives permission and draws attention to dependencies, so its effects cannot be separated from that reminder. These are repeated synthetic fixtures with one run per cell and two underlying defects. Differences among packages include implementation and versioning as well as wording.

## How we checked the work

The [grader](../src/agex_lab/standing_grade.py) compares the saved output with an independent calculation, checks the original input, then removes the answer and runs the saved program with unseen inputs in a fresh workspace without peers. All original examples hide the bug. The calendar oracle expands occupied minutes into sets. The expense oracle uses exact fractions, including totals above floating-point integer precision. Customized apps must also pass a separate policy probe on inputs free of the upstream bug.

For a verified adoption, the pin must match the provider source, commit and file digest. On a disposable copy we then restore the old dependency and require the correct app to fail. A local edit can also be decisive under that substitution without matching a clean upstream pin. An app can pass without either, for example by implementing a workaround. A changed pin in an unaffected control counts as extra maintenance even if the export remains correct.

The [audit](../src/agex_lab/standing_report.py) checks the parent hashes, protocol, histories, prompts, tool descriptions, notices, initial files, trial archives and usage ledger. It additionally replays each app on 40 generated inputs as a sensitivity check. These inputs were added after the live experiment started and are separate from the frozen score.

## Reproduction

Use the [Round 17 editable SDKs](communication.md#reproduction) and the local Round 17B archives and grades. The [fixtures](../src/agex_lab/standing.py), [runner](../src/agex_lab/standing_trial.py) and grader were frozen at lab `222035e`. From the lab root, use a fresh destination. Only the command with `--live` sends synthetic workspaces to model providers and can incur charges.

```sh
export PYTHONPATH="$PWD/src"
python -m pytest -q tests/test_standing.py
python -m agex_lab.standing_trial runs/round17-main runs/new-18
python -m agex_lab.standing_trial runs/round17-main runs/new-18 --live --workers 8
python -m agex_lab.standing_report runs/round17-main runs/new-18
```

The original traces and frozen grades stay local in ignored `runs/round18-main/`. Each turn allowed 12 requests and up to 2,500 output tokens per request. The four models were `openai-responses:gpt-6-luna`, `anthropic:claude-haiku-5-5`, `anthropic:claude-sonnet-5-5` and `openai-responses:gpt-6.1-sol`.
