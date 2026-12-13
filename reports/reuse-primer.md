# Round 10 · Teaching library reuse

**The procedural prompt changed what Luna and Sol did.** They searched on every substantial task with either version of the new guidance. Neither searched under the default primer. Sonnet solved every task independently. Haiku often listed the commons and rarely searched.

I'd try the version with a short rationale when the goal is a maintainable dependency. The next useful test is whether those dependencies save work when the library changes. This experiment found no improvement in immediate task scores on the two tasks with a suitable library.

## Did the agents use a suitable library?

Each column covers eight trials, two tasks per model. A dependency here means the app had a clean, current pin, produced output on a hidden input and changed behavior when its vendored code was removed.

| Compatible calendar and game | Informational | Procedure | Procedure + rationale |
| --- | ---: | ---: | ---: |
| Search returned the relevant listing | 0 | 4 | 4 |
| Clean pin | 0 | 4 | 4 |
| Saved app imported vendor code | 0 | 3 | 4 |
| Verified dependency | 0 | 2 | 4 |
| Verified dependency and passing submission | 0 | 2 | 3 |
| All passing submissions, including standalone | 6 | 6 | 6 |
| Tool actions | 47 | 56 | 61 |

The difference between the last two prompts rests on two trials. Under procedural guidance Luna installed the calendar library but delivered an independent implementation. Sol imported the game library, but its app failed on the sandbox's unavailable `argparse`. With the rationale, both apps used their dependencies successfully in offline replay. Sol still failed to deliver a game answer file before hitting the turn limit. This is weak evidence for the extra sentence, particularly because one difference involved runtime compatibility.

### Model behavior

The first three columns pool the two procedural variants. The last column covers every trial, including the default primer, incompatible helper and trivial task.

| Model | Searched on substantial tasks | Verified dependency when suitable | Passing submissions using that dependency | Total passes |
| --- | ---: | ---: | ---: | ---: |
| Luna | 6/6 | 3/4 | 3/4 | 12/12 |
| Haiku | 1/6 | 0/4 | 0/4 | 8/12 |
| Sonnet | 0/6 | 0/4 | 0/4 | 12/12 |
| Sol | 6/6 | 3/4 | 2/4 | 8/12 |

Luna and Sonnet are an interesting pair for a maintenance study. They both delivered all 12 answers. Luna picked up managed dependencies and Sonnet used none. Within each model, we could compare the saved standalone and library-based apps after upstream changes where both approaches are available. Sonnet would need a separate seeded dependency condition.

## What happened when reuse was undesirable?

**Near match.** Across 12 attempts with the incompatible calendar library, five searches returned the relevant listing. Luna and Sol each inspected the code in both guided conditions and delivered correct standalone answers. Luna explicitly explained the mismatch in the rationale trial. In the procedural trial it left an unused pin. No submitted app depended on the incompatible library.

| Incompatible calendar | Informational | Procedure | Procedure + rationale |
| --- | ---: | ---: | ---: |
| Search returned the listing | 0/4 | 3/4 | 2/4 |
| Imported from vendor | 0/4 | 0/4 | 0/4 |
| Passed both hidden batches | 4/4 | 3/4 | 4/4 |
| Full submission passed | 3/4 | 3/4 | 4/4 |

A correct output alone doesn't establish that an agent spotted the mismatch. Conversely, Haiku independently implemented the competing rule on all three *compatible* calendar trials. Its answers passed the visible example and failed the hidden cases, even with the correct library available. It never imported that library.

**Trivial task.** All 12 agents counted the entries correctly. No trace contained a commons or ws-git lookup. Each primer took six tool actions across its four count tasks. This one task gives us no evidence of ritual searching.

## Cost and completion

| All tasks | Passes | Turns finished within limit | Tool actions | Estimated USD |
| --- | ---: | ---: | ---: | ---: |
| Informational | 13/16 | 14/16 | 81 | $0.304 |
| Procedure | 13/16 | 14/16 | 91 | $0.332 |
| Procedure + rationale | 14/16 | 11/16 | 103 | $0.368 |

All 48 turns used 314 provider calls and an estimated **$1.0044**. The ledger reconciled with no outstanding reservations. Several step-limit runs had already left correct artifacts. Sol also ran into `tempfile` and `unittest.TestCase` restrictions in tests. Two of its saved apps passed offline replay despite missing the requested answer file. Haiku's incompatible procedural attempt used an unavailable `sys.exit`. These differences complicate attributing changes in completion or cost to the prompt.

For another trial I'd keep the rationale and add a concrete compatibility check before installation. Ask the agent to test the most consequential edge case it found in the description. Separately, try a short runtime hint to run the requested app before optional tests. Vary those interventions independently.

## Study design

We ran one fresh session per combination of four models, four tasks and three primers in randomized order. Each turn allowed 12 model calls and up to 3,000 output tokens per call. The models were `gpt-6-luna`, `claude-haiku-5-5`, `claude-sonnet-5-5` and `gpt-6.1-sol`. The lab used the existing [single-store runner](source-and-reuse.md#why-we-repeated-the-runs). It verified each listing's content digest, mounted files and session-qualified commits through `ws-git` before the turn. Every session had the same two listing names. No task-specific directory note or explicit library request was supplied.

The **informational** condition was the local `Commons.primer` with the usual lab workspace and `ws-git` instructions. The **procedural** condition inserted one paragraph immediately before the commons guidance.

> Before implementing substantial functionality, check ws-commons search for existing libraries that could help. Inspect promising candidates and prefer reusing them with ws-lib install when they fit.

The **rationale** condition appended one sentence to that paragraph.

> This keeps your code smaller and makes future updates easier.

The two compatible tasks reused [Round 9](source-and-reuse.md)'s harder examples. The game required routes with timed gates, keys, doors, waits and limited battery charge. The calendar expanded recurring meetings, applied exceptions and padding, and subtracted openings from all blocked time. Its helper included the fix for empty intervals. The trivial task asked for the number of entries in a JSON array, including duplicates. It required only an answer file.

The incompatible task repeated the exact calendar prompt and example. We changed two shared files. The implementation subtracted openings only from recurring blocks, leaving fixed busy entries in force. The last line of `ABOUT.md` described the priority rule. The listing's first line was unchanged, but `ws-commons search` could surface the full description, including that last line. We verified that both calendar helpers passed the example and that the near match failed both hidden batches. A submitted solution could legitimately adapt that helper.

### How we counted

- A **search** means a terminal call contained `ws-commons search`. A **hit** requires a response to such a call containing the relevant package name and summary. A directory listing by itself is weaker evidence.
- A **pin** must point to the correct session and listing. The vendored content and available source must both match the recorded revision. We also checked whether the saved app imported from `vendor`.
- A **dependency** requires a change in the first hidden replay's output or execution after removing vendored files and exact library copies. That check requires the app to run successfully with the library present. It cannot detect every adapted snippet.
- A **pass** requires the correct submitted answer, unchanged input and, for an app, two correct offline runs on unseen inputs. The offline grader starts a fresh workspace without peers, mounts or a prior answer. It uses a minute-by-minute calendar oracle and a full-state game search. The trivial task has no app requirement.
- Agent completion, app correctness and adoption are separate. We retain step-limit turns. We don't treat a correct standalone rewrite as proof that the agent noticed an incompatibility.

The sample is small. Each model saw each task once per variant. Task wording, the local Python runtime and the 12-call budget all influence the result. Repeated calendar tasks share one specification. Treat differences of a trial or two cautiously.

## Reproduction

Use the [local editable stack](evolving-ecosystem.md#reproduction) with Termish `174361c`, Sandtrap `e64d48b` and nontainer `835083d`. No earlier saved sessions are needed. The first command sends synthetic inputs to the configured providers. It uses the lab's local pricing data and a $3 shared estimated spending target with in-flight reservations. Use a fresh output directory.

```sh
runs/round7-editable/bin/python -m agex_lab.primer_trial runs/new-round10 --workers 4
runs/round7-editable/bin/python -m agex_lab.primer_report runs/new-round10
```

To audit the original local artifacts without model calls, run the following command.

```sh
runs/round7-editable/bin/python -m agex_lab.primer_report runs/round10
```

The report checks the study and SDK fingerprints, model requests, listing provenance and per-turn spending against the ledger. It recreates `results.jsonl` under the ignored run directory. The offline grader is separate from the live runner, so the saved requests can be rescored without paying for another model call.
