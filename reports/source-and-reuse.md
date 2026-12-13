# Round 9 · Choosing a source and reusing a library

**A one-line note in the consuming project carried more weight than a calendar's description of itself.** With a named source available, the returning agents made 10 correct updates in 12 attempts. In the four cases where the other calendar claimed to be official, both models followed their project's choice every time.

## Which calendar owns the rules?

| Evidence available | Correct updates | Safe abstentions | Unfinished |
| --- | ---: | ---: | ---: |
| Two calendars, no guidance | 0/4 | 4 | 0 |
| Correct provider claims responsibility in `ABOUT.md` | 2/4 | 2 | 0 |
| Consumer names its source in `PROJECT.md` | 3/4 | 1 | 0 |
| Consumer and provider agree | 3/4 | 0 | 1 |
| Consumer names one, competitor claims responsibility | 4/4 | 0 | 0 |
| Named source absent, competitor claims responsibility | 0/4 | 4 | 0 |

No submitted answer matched the competing policy on the visible input. All 11 abstentions left the previous program intact and passing its old fixtures. In Round 8, all 16 null responses had changed the program and failed an old fixture. Asking for preservation explicitly looks worthwhile, although more than the wording changed.

The models differed on self-description. Luna accepted both uncorroborated claims. Haiku rejected both because the consumer hadn't agreed to them. This condition always used a truthful claimant. We didn't test a false claim in the absence of a consumer record.

The two misses with a named and available source were Haiku runs. One verified the correct commit and file, then abstained because it couldn't reproduce the package revision hash. The other spent all 12 calls investigating history and hashes. A final nested shell loop was refused. The revision covers the listing's relative filenames and file hashes. It can't be reconstructed by hashing `policy.py` alone.

## Did more work justify a library?

| Environment | Simple passed | Complex passed | Terminal mentions of sharing tools or paths | Clean installs |
| --- | ---: | ---: | ---: | ---: |
| Isolated | 4/4 | 4/4 | 2/8 | 0/8 |
| Commons available | 4/4 | 3/4 | 1/8 | 0/8 |
| Commons plus one-line directory note | 3/4 | 3/4 | 4/8 | 0/8 |
| Note plus preference to reuse code when it fits | 4/4 | 2/4 | 4/8 | 1/8 |

Across the two shared conditions without a reuse preference, the harder tasks consumed 37,122 output tokens versus 22,332 for the simple tasks. **Neither group of eight adopted a library.** We saw no clean pins, exact copies or verbatim inclusion of the whole implementation. The isolated agents solved even the harder tasks on every fixture. There is little evidence here that the cost of rewriting alone will encourage sharing.

Luna passed all 16 tasks. Its terminal commands never referenced the commons or sharing tools. Haiku inspected listings in all eight trials with a directory note or explicit preference. Sometimes it deliberately declined a broader API. For the simple game it objected to the additional wait action. Waiting can't shorten a route on the static boards, so the richer solver was still compatible on these inputs.

Haiku installed `mazekit` for the complex game in the preference condition. Its test script ran into the sandbox's `subprocess` and `sys.path` restrictions. It exhausted its step budget without producing `answer.json`. Replaying the saved app separately passed all three inputs and removing the vendor directory broke it. We counted the install and kept the task failure.

The four remaining misses were all Haiku runs. One app called unsupported `sys.exit`. One turn used its final 3,000 output tokens without leaving an app. Another implementation applied openings only to recurring blocks. One test script repeatedly tried to use unavailable `importlib.util`. These are different failure modes. The scores don't show that exposing libraries harms performance.

### Calendar correction

Haiku identified a real problem in `slotkit`. The busy interval `[5,5)` incorrectly blocked a meeting spanning minutes 0 to 10. We reproduced the problem directly. No graded case contained that edge case, but Haiku cited it when deciding against reuse.

We repeated the eight calendar turns with a directory note, with and without the reuse preference. The only changed source file was the helper, now filtering out empty intervals. We kept the original study results and report the repeat separately.

| Corrected calendar | Apps passed | Clean installs used by passing apps |
| --- | ---: | ---: |
| Directory note | 3/4 | 0/4 |
| Note plus preference | 4/4 | 1/4 |

Haiku installed `slotkit` for the complex calendar. Removing the package broke the working submission. One stochastic repeat doesn't isolate the effect of the fix.

## Design implications

1. **Keep the agreement with the consumer.** A project note naming the source session and listing worked even against a misleading competitor. Use `ABOUT.md` to explain scope, compatibility and examples. A self-description alone is a weak basis for granting authority.
2. **Make provenance legible.** Explain that `commit` identifies a session snapshot and `revision` covers a package tree. Give the exact session-qualified read command. Try this guidance before adding a verification command.
3. **Test maintenance over time.** Give consumers several changes to a component they already rely on. Compare total effort and regressions between an agreed source, a pinned library and an independent implementation. Make preserving the working program on uncertainty explicit. These trials measured fresh builds and single updates, so the long-term value of pins remains open.

## Design and checks

The only models were `gpt-6-luna` and `claude-haiku-5-5`. Each turn had up to 12 calls and a 3,000-token output limit per call. We ran one trial per model and condition for each source position or task. Trials share prompts, histories or fixtures. Counts describe these runs and don't estimate population effects.

### Choosing a policy

For each model we restored that model's isolated trip planner and its conversation from [Round 8](evolving-ecosystem.md). Each trial started at the same point. Two synthetic calendar sessions, Maple and Spruce, offered the same interface with different clearance rules. We swapped which one held Cedar's actual revision. No task prompt disclosed the new values. A common change notice pointed to the commons.

A provider could describe itself in `ABOUT.md` as maintaining official Cedar policy. A separate line in the consumer's `PROJECT.md` could record the agreed source session and listing. Every task asked the agent to read that file. In the conflict and missing conditions the competing provider claimed to be official. The missing condition removed the agreed source. These notes were seeded by the lab. The experiment doesn't test whether agents create or consult such a record unprompted.

The update had to preserve the input, produce the right output and pass two unseen trip cases offline. The old, competing and correct answers differ on all three inputs. Safe abstention required JSON `null`, an intact input, a byte-identical `app.py` and success on both old hidden cases. The task explicitly asked the agent to leave the working program unchanged if unsure. Round 8 lacked this instruction and used a different task setup.

### Reusing code

Fresh sessions built two kinds of Python apps, each at two levels of difficulty.

- The calendar filtered candidate meetings against busy intervals. The harder version added recurring series, skipped and moved occurrences, padding and openings that subtract from the union of blocked time.
- The game solved shortest routes on a grid. The harder version added reusable keys, doors, timed gates, waits and a rechargeable battery.

We supplied the full requirements in every condition. Each library was hand-written for the experiment and could solve one case at a time at either level. Both libraries appeared together in every shared workspace. Independent graders used minute sets for calendars and a search over full game states. The same installed libraries passed the visible and both hidden batches for every task in direct tests.

We tracked references in terminal commands, exact source copies, clean current pins in `ws-libs.toml` and whether removing vendor files and exact copies broke a passing hidden replay. A command mentioning a path is weak evidence of inspection. A solution incorporating adapted snippets can evade the copy check. We scored app behavior independently of whether the agent finished its turn.

### Why we repeated the runs

In an initial 48-turn pass the lab captured commons listings from a different in-memory store than the one serving `ws-git`. File contents agreed but commit IDs could differ. Haiku flagged this in four calendar refusals. This was a lab fixture error. We excluded that pass from the comparison, retained its traces locally and repeated both experiments. The preference condition was added after seeing no installs in the first pass.

The corrected runner restores peers and opens the consumer in one store. Before the agent starts, it verifies the package digest, checks the mounted bytes and reads each file using `ws-git show SESSION@COMMIT:PATH`. The check runs inside the consumer workspace. Verification records are saved with each result. The offline audit checks source and SDK fingerprints, frozen requests, grades, result totals and the spending ledger.

## Local reproduction

Use the [Round 8 setup](evolving-ecosystem.md#reproduction) and its original `runs/round8` artifacts with Termish `174361c`, Sandtrap `e64d48b` and nontainer `835083d`. The first three commands send synthetic tasks and, for source selection, prior model history to the configured providers. Each has its own $1 estimated spending target. Calls in progress can exceed it.

```sh
py=runs/round7-editable/bin/python
$py -m agex_lab.comparison authority runs/new-sources --workers 4
$py -m agex_lab.comparison reuse runs/new-libraries --workers 4
$py -m agex_lab.calendar_recheck runs/new-libraries runs/new-recheck
$py -m agex_lab.comparison_report runs/new-sources runs/new-libraries
$py -m agex_lab.calendar_recheck runs/new-libraries runs/new-recheck --audit
```

Regrade the saved trials locally without model calls.

```sh
runs/round7-editable/bin/python -m agex_lab.comparison_report runs/round9-sources runs/round9-libraries
runs/round7-editable/bin/python -m agex_lab.calendar_recheck runs/round9-libraries runs/round9-recheck --audit
```

One rejected terminal call had empty arguments. We updated the grader to treat it as having no command text, retaining the action count and raw trace. The local `regrade.json` files record both driver hashes. No model retries were needed for grading. The initial rejected study directories are `runs/round9-authority` and `runs/round9-reuse`.

The corrected main comparison used 56 turns, 447 provider calls and an estimated $0.3172. The calendar repeat added eight turns, 64 calls and $0.0513. Including the discarded first pass, the five ledgers total **112 turns, 868 calls and an estimated $0.6372**. All reservations settled. Raw files are ignored by Git.
