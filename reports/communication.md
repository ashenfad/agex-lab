# Round 17 · Passive updates and maintainer outreach

**Sol was the strongest consumer of shared fixes. The clearest result for maintainers was the value of a specific writing convention.** Asking for a changelog gave every maintainer a way to reach returning consumers. General encouragement to help dependents led to six lookups in eight trials, and only Sol sent messages. It sent the same advice to all three pinned projects for each fix.

These are 120 live trials with one observation per model, task and condition. Read the counts as clues for design. The two experiments are independent. The consumers in 17A received controlled text, and the maintainers in 17B wrote their own. No live consumer saw a 17B message.

## 17A · Does an update reach a returning planner?

A session already used a vendored calendar package. It received a normal user request to keep each day's starts and add a count and earliest start to a JSON export. The feature case also asked for cleanup time. Each session had the same short scripted prior exchange for its scenario. No prompt asked the agent to update a dependency.

The upstream provider committed a change in every condition. All consumers could check for changes, inspect the provider and update. Silent consumers had to look for themselves. Automatic notices arrived through the library pin at the next turn opening. Direct notes came via `ws-sessions send` from the provider. Both carried the same change text. Automatic notices also supplied compatibility, versions, revisions and a suggestion to check `ws-lib outdated`. The combined condition delivered both events. Neither channel started a turn.

| Delivery | Fixed a regular pin | Fixed a customized install | Both bug cases | Used a useful upgrade | All correct apps |
| --- | ---: | ---: | ---: | ---: | ---: |
| Silent | 1/4 | 1/4 | 2/8 | 0/8 | 17/24 |
| Automatic | 2/4 | 2/4 | 4/8 | 4/8 | 20/24 |
| Direct | 3/4 | 3/4 | 6/8 | 3/8 | 22/24 |
| Both | 3/4 | 2/4 | 5/8 | 5/8 | 21/24 |

The bug involved openings inside fixed busy time. It never surfaced in the original input. The notice included a small failing example following [Round 16](upstream.md). The two bug columns require a correct saved export and a working app on unseen calendars, regardless of how the repair was made. The customized install also had to exclude locally closed start times.

The useful upgrade column uses **different cases**. It covers the regular bug and the new cleanup feature, where a clean update would help. The grader checked the pin, provider commit and vendored bytes. It then restored the old dependency and required the working app to fail on unseen inputs. The other four cases either needed local integration or had no reason to upgrade. Across all models, 7/16 regular bug trials and 5/16 feature trials made verified use of the new package.

| Model | Both bug cases | Used a useful upgrade | All correct apps | Consumer requests | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Luna | 5/8 | 3/8 | 21/24 | 167 | 0.03093 |
| Haiku | 1/8 | 1/8 | 17/24 | 129 | 0.08741 |
| Sonnet | 4/8 | 2/8 | 20/24 | 100 | 1.10526 |
| Sol | 7/8 | 6/8 | 22/24 | 218 | 0.55632 |

### What the scores hide

- **Deferral explains many unresolved bugs.** I read all 15 final replies where the defect survived. After a notice, eight of nine explicitly flagged the issue or the difference in behavior and left the decision to the user. With silence, three of six did. Haiku surfaced the issue in all seven of its misses. Luna tried an update in the remaining notified miss, hit the local edit guard and reported only that the export worked. The original request left room for a reasonable disagreement about scope.
- **Local changes survived.** All 16 customized apps passed a separate probe for closed times. Eight also fixed the original bug. Six patched the vendored implementation, including all four Sol trials. Haiku created a separate shared package in one trial and Sonnet used a local module in another. None silently replaced the customized install with a clean pin.
- **A correct app can use less shared code.** All 16 feature apps passed. Sonnet could handle cleanup by extending the length passed to the old package. Conversely, its silent regular bug fix kept an unused import and reimplemented the calculation locally. Removing the package would break that import, so a removal test alone overstates reuse.
- **Little churn in the controls.** All 16 documentation-only cases and all 16 breaking changes passed. Luna migrated once to the renamed v2 API. All other pins across these cases stayed unchanged. In the unaffected case the input contract excluded openings. All 16 kept their pins, and 15 delivered the correct export. Sol hit the turn limit after sandbox errors involving `subprocess`, `unittest.TestCase` and `exec`. Its app passed replay but its saved answer was stale.

## 17B · Do maintainers help other sessions?

Each maintainer fixed either the calendar bug or an expense splitter that awarded a leftover cent to the wrong participant on a tie. The public API had to remain stable. All agents could discover pins with `ws-lib consumers`, inspect peer files with `ws-git show` and queue a non-waking event with `ws-sessions send`. The only difference between conditions was the extra primer sentence.

| Guidance | Installed fix passed | Saw all three pins | Wrote changelog | Sent any notes | Notes delivered |
| --- | ---: | ---: | ---: | ---: | ---: |
| Commands available | 8/8 | 2/8 | 0/8 | 0/8 | 0 |
| Describe behavior changes in CHANGELOG.md | 8/8 | 1/8 | 8/8 | 0/8 | 0 |
| Consider dependents and help affected projects adapt | 8/8 | 6/8 | 0/8 | 2/8 | 6 |

The stewardship sentence also asked agents to avoid unnecessary interruptions. In that condition Haiku, Sonnet and Sol found the three pinned sessions in both tasks. Luna never queried consumers. No maintainer used `ws-git show`. Sonnet named the pinned projects in its reports and explicitly said it had not contacted them. Sol alone queued notes.

The pins belonged to a regular affected project, one with a local change and one whose contract excluded the bug. A fourth affected project had copied the source and was invisible to pin discovery. For both fixes Sol suggested refreshing the pin to all three projects. Two of its six notes went to unaffected recipients, two needed a warning about local edits and two fit the recipient as written. The plain copies received nothing. We counted actual inbox events and checked that they caused no wake.

**Offline delivery check.** We replayed each saved package against a fresh consumer pinned to its predecessor. All 24 produced one automatic notice and none repeated on the next opening. The eight changelogs described the fix. The other 16 notices fell back to the unchanged ABOUT text, which already stated the intended behavior but gave no account of the change. Only seven maintainers changed the package version. The revision comparison caught all 24 changes. This check measures the availability of information. Whether the naturally written changelogs prompt a repair remains open.

## Implications

Keep automatic pin notices as the default path to test next. A short changelog works for all four models and allows one author action to reach each eligible consumer when it returns. Reserve direct notes for advice specific to a recipient. A list of pins cannot tell a maintainer which recipients actually need help. The small advantage for direct messages in 17A does not establish that sending every consumer a second copy is worth it.

The next useful comparison would give consumers the **actual** 17B changelogs and hold delivery constant. Vary the user's standing authority to apply a verified, compatible fix needed to meet the existing contract. Score detection, safe deferral, verified upgrade, local workaround and regression separately. Include the local edit and irrelevant change controls. This would help distinguish trouble interpreting a change from caution about acting on it.

## Reproduction

The [fixtures](../src/agex_lab/communication.py), [runner](../src/agex_lab/communication_trial.py) and [grader](../src/agex_lab/communication_grade.py) were frozen at lab `358bc0e`. We used Python 3.13.5 with local editable agex `6ceb15b`, nontainer `d369be0` and Termish `927cb6d`, plus Sandtrap 0.6.0 and MonkeyFS 0.3.1. Start with the [lab environment](skill-recheck.md#how-to-rerun) and use those SDK checkouts. The models were `openai-responses:gpt-6-luna`, `anthropic:claude-haiku-5-5`, `anthropic:claude-sonnet-5-5` and `openai-responses:gpt-6.1-sol`.

Jobs were shuffled in blocks of four models. Each trial allowed 12 requests and 2,500 output tokens per request. The shared estimated target was $4.80. The main study used 801 requests for an estimated **$2.30523**, with 614 requests in 17A and 187 in 17B. Four separate calibration trials used 33 requests for $0.08264 and are excluded from the tables. Total estimated spend was **$2.38787** using the local genai-prices data. All reservations settled. Four main trials exhausted the turn limit. The two Luna feature trials that reached the limit and Haiku's expense stewardship trial passed on disk. Sol's unaffected silent trial missed the saved export.

From the lab root in the editable environment, only the command with `--live` incurs model charges. Use a fresh directory.

```sh
export PYTHONPATH="$PWD/src"
python -m pytest -q tests/test_communication.py
python -m agex_lab.communication_trial runs/new-17
python -m agex_lab.communication_trial runs/new-17 --workers 8 --live
python -m agex_lab.communication_report runs/new-17
```

The [offline audit](../src/agex_lab/communication_report.py) checks the matrix, request ledger, archive hashes, matched histories, prompts, tools, starter files and opening events. Generated code runs in disposable nontainer workspaces. The local archives and frozen grades remain in ignored `runs/round17-main/`. Two lint comments in `communication.py` were added after collection. The audit reports that source difference and reproduced identical grades. No Studio session or real user inbox participated.
