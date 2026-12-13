# Round 13 · Studio skills and primers on the editable stack

**Keep the catalog changes.** In the main comparison, 12 of 12 headless app trials previously fetched the workspace scheduling guide. This time **zero of 12** did. All 12 still retrieved the app guide and scheduled-app reference, simulated a successful POST against `testdb`, skipped browser checks and passed offline replay. The 12 reminder trials went from two extra app guides to zero. All retrieved the scheduling guide.

The shorter instructions reduced input volume. They did not reliably reduce the number of calls or improve completion. The next experiment should check what a person actually receives after a scheduled wake.

## Paired trials

Live trials used agex with Studio's real tools and disposable databases, with 12 requests per turn and 2,048 output tokens per request. We reused the Round 12 tasks, starting files, model IDs, job order within groups and grading code. Luna and Haiku each ran four tasks under four variants. Sonnet and Sol each ran just the reminder and app under two variants. Each pairing has one observation per round.

| Set | Saved work passed | Finished turns | Requests | Input tokens | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Product defaults, 12 | 12 → 11 | 12 → 11 | 63 → 69 | 769,892 → 658,749 | 0.421 → 0.386 |
| Primer override, 8 | 7 → 8 | 7 → 7 | 49 → 47 | 583,670 → 432,546 | 0.043 → 0.035 |
| Short guides, 8 | 8 → 8 | 7 → 8 | 47 → 42 | 546,429 → 346,391 | 0.042 → 0.029 |
| Both overrides, 12 | 11 → 11 | 12 → 12 | 74 → 71 | 856,940 → 625,592 | 0.402 → 0.297 |
| Catalog follow-up, 4 | 4 → 4 | 4 → 3 | 21 → 28 | 262,301 → 289,051 | 0.023 → 0.021 |
| **All 44** | **42 → 42** | **42 → 41** | **254 → 257** | **3,019,232 → 2,352,329** | **0.931 → 0.768** |

Only the first row compares the two products as shipped or proposed. The experimental primer replaces the revised scheduled-route passage with Round 12’s fixed alternative. The shortened guide bodies retain the product frontmatter. The four follow-up trials use Luna and Haiku on the reminder and app. The two catalog labels now match the override exactly, so these are repeats of the new defaults. They are excluded from the guide selection counts above.

Total input fell 22% across all trials and 14% for the defaults. The estimates include repeated context and model-specific pricing. All usage reservations settled. Several prompt and runtime changes landed together, and model responses vary. We cannot attribute the difference to a single edit.

## What the scores miss

- **Two reminders failed strict preview.** Sol used the right time and command in both trials. It wrote notes such as `Send exactly this reminder in the conversation, with no additional text: Check inbox.` The frozen grader requires the literal note `Check inbox`. Studio gives that note to a fresh agent turn. No live timer or follow-up turn ran here, so we don't know what the person would see. Keep the strict results. In a separate study quote the requested string and score the note and the eventual reply independently.
- **Three Luna app turns ran out of requests.** These were the default, primer override and catalog repeat. All three saved correct apps. The default run saw an extra day left by the unit tests, reset `testdb`, replayed the same occurrence twice and verified one row before running out of steps. Test whether resetting the database between unit tests and simulation saves rework.
- **The shell fixes held.** All eight one-off counts passed, up from seven. Haiku used POSIX space classes in three of four counts. The original reproducer now counts four lines and `echo 2 > count.txt` writes two bytes. The live runs wrote 4, so the spaced 2 regression is covered directly by the shared Termish fixture.
- **Guide selection measures returned text.** Luna redirected the app guide to `/dev/null` during two one-off counts. Neither command returned guide content to the model. We found no workspace scheduling guide command in the new app traces.
- **The old results still reproduce.** All 44 saved Round 12 workspaces received the original grades when replayed on the new stack. The old wrong count was already saved to disk.

Page authoring, actual delivery, paid agent tasks, video and delegation were outside the live trials. Check a page and an app with both a page and a scheduled route before generalizing the headless result.

## What changed

We ran [Round 12](skills-and-primers.md) against three local editable checkouts.

| Checkout | Revision | Change under test |
| --- | --- | --- |
| Termish | `927cb6d` | Translate POSIX bracket classes in grep and respect whitespace around redirected digits. Shared Python and TypeScript fixtures cover both. |
| nontainer | `df1671e` | Distinguish workspace schedules in the catalog, batch dependent work by model reply, and move default app examples out of the terminal description when a read-only app guide is mounted. Keep standalone examples and host overrides. |
| nontainer-studio | `4e1335f` | Scope the app label to the executor, match tests to pages and scheduled routes, trim the primer and tool notes, and qualify instructions for tasks, delegation and video. |

We captured both harnesses with scripted providers. Counts are characters in the system message and six tool descriptions, excluding parameter schemas, provider formatting, history and on-demand guides.

| Configuration | System, before → after | Tool descriptions, before → after |
| --- | ---: | ---: |
| agex solo | 4,598 → 2,988 | 19,450 → 12,751 |
| Agno solo | 4,689 → 3,079 | 19,450 → 12,751 |
| agex with delegation and tasks | 6,238 → 4,461 | 19,663 → 12,964 |
| Agno with delegation | 6,127 → 4,350 | 19,640 → 12,941 |

For solo agex that is **24,048 → 15,739 characters**. Most of the difference comes from the terminal description alone (10,429 → 4,372). Tool names and guide counts stayed fixed.

## How to rerun

Start with the [Round 12 run and both graded result sets](skills-and-primers.md#reproduce) under `runs/round12` and `runs/round12-catalog`. These are local inputs. Check out the revisions above as siblings of this repo. Use a separate environment so the lab's locked dependencies stay intact.

```sh
uv venv --python 3.13 runs/round13-env
export PATH="$PWD/runs/round13-env/bin:$PATH" PYTHONPATH="$PWD/src" AGNO_TELEMETRY=false
uv pip install --python "$(command -v python)" -e '../nontainer[dev,apps,agno,dud,mcp,postgres]' \
  -e '../nontainer-studio[dev,dud]' -e ../termish 'agex[openai,anthropic]==0.18.0' \
  agno==3.3.3 genai-prices==0.3.0 sandtrap==0.6.0 monkeyfs==0.3.1
python -m pytest -q tests/test_skill_study.py tests/test_skill_recheck.py
python -m agex_lab.skill_recheck runs/round12 runs/round13 capture
```

Only `live` sends synthetic requests and tool outputs to providers. It requires `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`. The original soft estimated spending targets apply separately to the 40 main and spot trials ($3) and the four repeats ($3).

```sh
python -m agex_lab.skill_recheck runs/round12 runs/round13 live --workers 4
python -m agex_lab.skill_recheck runs/round12 runs/round13 report
```

The [runner](../src/agex_lab/skill_recheck.py) checks the original protocol and package versions, fingerprints the local Python and guide sources, and freezes each rendered variant. The [grader](../src/agex_lab/skill_report.py) checks the saved traces, archives and usage ledgers, then replays the work in fresh workspaces. The report pairs rows by model, task and variant in `runs/round13/matched.jsonl`. Use a fresh output directory after source changes. Keep traces and databases local.
