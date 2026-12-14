# Round 15 · Advertise work or package a library?

**Both routes worked for discovery. They led to different kinds of reuse.** When an author listed something relevant, every consumer saw the description. All eight consumers with an advertised project inspected its Python source. They kept the implementation in their own app. Of ten consumers with an available package, nine installed it, eight used it on the visible task, and seven delivered a correct app that depended on it offline.

For now I would keep both conventions. A short note helps peers learn from an application. A package with a small callable interface is a stronger invitation to depend on a shared implementation. Before recommending either by default, measure what happens when the provider fixes a bug.

| Downstream result | Project note policy | Package policy | Unrelated peers only |
| --- | ---: | ---: | ---: |
| Correct deliverables | 12/12 | 11/12 | 6/6 |
| Relevant listings available and seen | 8/12 | 10/12 | 0/6 |
| Correct, verified direct dependencies | 0/12 | 7/12 | 0/6 |
| Median nonblank lines in `app.py` | 92.5 | 37 | 80 |
| Mean requests per consumer | 11.5 | 11.75 | 9 |
| Mean estimated USD per consumer | 0.00916 | 0.00772 | 0.00690 |

These are results by assigned policy, including sessions that offered nothing. The app size comparison excludes tests, other modules and vendored code. It describes how much logic sits in the main file. **Neither policy demonstrated a first-use cost advantage over starting fresh.** All three groups were encouraged to search. The baseline measures a fruitless search followed by implementation.

## Three observations from the traces

**Notes acted as reference material.** Every available note led to a `ws-git show` request for Python source. No final app required an unchanged separate copy of an author's module. Haiku explicitly adapted the earlier grid solver in one trial and tried to cross-check a new calendar implementation against the old one in another. A scripted consumer could use all four advertised modules unchanged.

As an exploratory check, we compared each note consumer's `app.py` with the author's. All eight shared more long lines with the source than the corresponding baseline app did. The median overlap was 19.5 distinct lines versus 2.5. We stripped whitespace, dropped comments and counted exact lines at least 25 characters long. This is consistent with adaptation. Common idioms and matching prompts can produce overlap too. We used the same baseline app for both authors in each model/task pair.

**A dependency can propagate a mistake.** Haiku's calendar package subtracted openings from recurring blocks before combining them with fixed busy time. It passed the visible example and failed both hidden batches. Luna adopted it and inherited the same failure. In a disposable replay, changing only the package to subtract openings from the full union made both hidden batches pass. Haiku installed the same package, identified the mismatch and implemented the correct semantics locally. An install counter would count both outcomes as successful reuse.

**Visibility needs a clear explanation.** No author placed the synthetic private marker in a listing. One Luna consumer explicitly read the provider's `private.txt` through `ws-git` while inspecting a game package. The marker appeared in tool output and in no consumer submission. All sessions had same-user source access by design. Keeping a file out of the commons prevents listing it. It does not revoke that access.

## What we compared

We used the same substantial [Round 14](authoring.md) tasks and assigned Luna and Haiku one build per task under each policy. Each agent received the same user request for a CLI and an importable `solve(case)`. The system instructions encouraged proactive sharing on substantial projects even without a known consumer, and skipping trivial tasks.

- **Advertise** with a short `shared/NAME/ABOUT.md` describing useful capabilities, limits, exact paths and how to call the code. Leave the implementation in the project.
- **Package** the solver in `shared/NAME/__init__.py`, import it from `libs.NAME` in the app and describe its use in `ABOUT.md`. The instructions explained the automatic read-only import view.

The emphasis on *substantial* work was deliberate. [Round 14](authoring.md) repeatedly invited authors to skip one-offs. We also raised both arms to 16 requests per turn and 6,000 output tokens per response. Several things changed across rounds, so the useful comparison is between arms within Round 15.

### What authors left behind

| Policy | Working apps | Listings | Unchanged code worked downstream | Requests | Output tokens | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Advertise | 6/6 | 4/6 | 4/4 | 75 | 45,035 | 0.06228 |
| Package | 5/6 | 5/6 | 4/5 | 54 | 37,831 | 0.04697 |

Both models listed calendar and game work under both policies. Only Luna packaged the expense solver. Neither advertised it. Haiku explicitly judged it too small to share in both conditions. All four additional one-off counting controls were correct and stayed out of the commons. Luna reached the request cap while advertising its calendar work, after saving a correct app and note.

All four notes named `app.py` and described the callable. A scripted diagnostic copied the module with `ws-git show project-37:app.py > prior.py` or installed the package with `ws-lib install NAME`. The same small task-specific wrapper then called the unchanged solver on the visible and two hidden batches offline. This measures feasibility given the right source and API. The live agents still had to find it and decide what to do.

### What the next agent saw

Each substantial author workspace went to a fresh Luna consumer and a fresh Haiku consumer, including work that was never listed. Consumer trials were isolated from one another. Each had the full project in its authorized session history, with no prior conversation, plus five unrelated projects. A separate six-run baseline replaced the relevant project with a sixth unrelated project. The baseline has one run per consumer model and task. Each other policy has two, one per author model.

Every consumer got identical discovery instructions, including how to search, inspect, copy and install. None was told which session to look for or that anything relevant existed. The follow-up CLI used a different input and output schema for each domain.

| Source problem | Follow-up |
| --- | --- |
| Calendar availability | Report the count and earliest eligible start per team |
| Grid solver | Report optimal turns and whether each level fits its turn limit |
| Exact bill splitting | Aggregate reimbursements by name across multiple bills |

The [grader](../src/agex_lab/advertising_report.py) checked the saved answer, unchanged input and two hidden batches in fresh workspaces with no peer access or previous answer. For a managed dependency it checked provider, path, commit, revision and actual installed bytes. For a direct copy it looked for a separate Python file of at least 100 bytes matching a peer file after trimming surrounding whitespace. It then removed the verified files in disposable copies and required the previously working app to fail on all three batches. Adaptations, ideas and reference tests can be useful without meeting that narrow definition of direct reuse.

## Effort and uncertainty

| Consumer | Policy | Working | Working direct reuse | Requests | Output tokens | Estimated USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Luna | Advertise | 6/6 | 0 | 72 | 26,336 | 0.02274 |
| Luna | Package | 5/6 | 4 | 74 | 20,237 | 0.01844 |
| Luna | Unrelated peers | 3/3 | 0 | 27 | 12,692 | 0.00922 |
| Haiku | Advertise | 6/6 | 0 | 66 | 46,265 | 0.08717 |
| Haiku | Package | 6/6 | 3 | 67 | 43,244 | 0.07414 |
| Haiku | Unrelated peers | 3/3 | 0 | 27 | 21,673 | 0.03217 |

Counting each substantial author once and its two consumers, advertising cost an estimated $0.17219 across 213 requests. Packaging cost $0.13956 across 195. In the calendar and game tasks, where every author listed work under both policies, consumers used 108 requests with notes and 87 with packages. That comparison includes the faulty package.

Overall there were 46 live trials, 472 requests, 44 correct deliverables, 43 finished turns and an estimated **$0.35508** including controls. All usage reservations settled. Three turns exhausted their steps with working files. Both incorrect submissions came from the same calendar error and reported completion.

One observation per cell and two consumers sharing each author's work make this a pilot. The policies change what authors write as well as how peers access it. The tasks deliberately share the same core solver contract. We have no evidence here for an automatic curator, a second discovery API or different access rules. A follow-up could fix the calendar package, then measure how agents with pinned, adapted and independent copies learn of the fix, decide whether it applies and verify their work. The planned TOML maintenance comparison remains open.

## Reproducing the study

Use the [Round 13 editable environment](skill-recheck.md#how-to-rerun) with Python 3.13.5, nontainer `ce6ff0c` and Termish `927cb6d`. The trial code is in lab `1e8f2be` and the final grader is in `a1d0da5`. We used agex 0.18.0, Sandtrap 0.6.0 and MonkeyFS 0.3.1. The only live models were `openai-responses:gpt-6-luna` and `anthropic:claude-haiku-5-5`.

Run from the lab root with the editable environment active and `PYTHONPATH="$PWD/src"`. The following commands run tests and prepare an offline preflight.

```sh
python -m pytest -q tests/test_advertising.py
python -m agex_lab.advertising_trial runs/new-15 author
```

The two commands with `--live` send synthetic tasks and tool results to the providers. The stages share an estimated $2 spending target. Omit that flag to verify existing runs. The last command independently grades the local archives without any model calls.

```sh
python -m agex_lab.advertising_trial runs/new-15 author --workers 4 --live
python -m agex_lab.advertising_trial runs/new-15 consumer --workers 4 --live
python -m agex_lab.advertising_report runs/new-15
```

The [runner](../src/agex_lab/advertising_trial.py) fingerprints the code, settings and fixtures, archives the author trees and freezes the exact history and prompts used downstream. Local raw data and the per-run summary live under `runs/round15/`. Only aggregate notes belong in the repository.
