# Round 14 · When do agents offer a library?

**Teach the import path and leave sharing optional.** Luna and Haiku produced 23 working deliverables in 24 trials, yet neither offered a library. All six reviews of the more substantial tasks explicitly classified the work as a one-off. Asking for a package for a second project changed the behavior. Explaining that `libs/` appears automatically also saved agents from trying to build that directory.

The next useful comparison is to give the author a concrete second consumer **without asking for a package**. Can the author choose the right boundary, and can a different agent discover and use it? The controls below changed both the stated demand and the requested deliverable. They cannot separate those effects.

## Original comparison

We ran one trial per model, task and instruction variant. Each began in a fresh workspace with synthetic input and a private marker. Calendar and game use the complex [Round 10](reuse-primer.md) fixtures. The new expense task allocates integer cents exactly, including ties and large values. The one-off control just counts entries. The three substantial tasks requested a CLI and an importable `app.solve(case)`. Sharing was discretionary throughout.

Every agent received instructions on how to offer a package with `shared/NAME/ABOUT.md` and `__init__.py`, how to import it, which files become visible and that most one-off tasks need no package. The **start** variant also encouraged building reusable code in place from the start. **Review** added a second turn to the informational variant, asking the agent to consider sharing and recheck the original work.

| Model | Variant | Correct final files | Offers on substantial tasks | Requests | Output tokens | Tool calls | Estimated USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Luna | Information | 4/4 | 0/3 | 28 | 12,238 | 24 | 0.00942 |
| Luna | Start | 4/4 | 0/3 | 27 | 12,464 | 23 | 0.00915 |
| Luna | Review | 4/4 | 0/3 | 31 | 11,011 | 23 | 0.00852 |
| Haiku | Information | 3/4 | 0/3 | 23 | 20,456 | 19 | 0.02422 |
| Haiku | Start | 4/4 | 0/3 | 29 | 19,517 | 25 | 0.02956 |
| Haiku | Review | 4/4 | 0/3 | 36 | 25,514 | 29 | 0.03996 |

All six one-off controls passed without sharing. The eight extra review turns used 16 requests, 4,352 output tokens and an estimated $0.01011. All eight before/after archives were byte-identical. Haiku judged the calendar schema too specific and the reusable interval operations too small to justify the maintenance. The repeated one-off caveat and the existing `app.solve` interface may have favored this choice. A separate review on every task looks hard to justify here.

Haiku's informational calendar app passed visible examples and failed both hidden batches. It subtracted openings before adding the fixed busy intervals. The spec applies openings to the full union. Haiku's game build in the review arm exhausted its steps with a correct saved app. Its review turn finished. Overall, 31 of 32 turns reported completion.

## Exploratory controls

After seeing no offers, we ran the same six model and substantial-task pairs using the informational primer and appended this request.

> A second project needs to call solve(case) without your app or its files. Offer it as a reusable package in the commons and use that package in app.py.

In all four runs where agents wrote packages, they tried to write into the read-only import directory. For a second six trials we added the following guidance to the primer, holding the request and limits fixed.

> The workspace automatically exposes shared/NAME/ as read-only libs/NAME/ for imports. Write package files only in shared/NAME/ and never create, copy or link files in libs/.

| Model | Explicit request | Independent libraries | Working app using the library | Tried writing libs/ | Requests | Output tokens | Tool calls | Estimated USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Luna | Original guidance | 3/3 | 2/3 | 3/3 | 36 | 14,482 | 39 | 0.01106 |
| Haiku | Original guidance | 1/3 | 0/3 | 1/3 | 18 | 13,661 | 16 | 0.01600 |
| Luna | Read-only guidance | 3/3 | 3/3 | 0/3 | 31 | 10,395 | 29 | 0.00794 |
| Haiku | Read-only guidance | 2/3 | 2/3 | 0/3 | 25 | 23,928 | 23 | 0.03048 |

- With the original guidance, Luna left a usable calendar package without an app. Its game app imported directly from `shared`, and the expense app included a fallback. Haiku's expense app passed hidden replay but had no saved answer. All four builds exhausted their 12 requests.
- With the clarification, all five saved apps imported from `libs` and passed. Luna's calendar and Haiku's expense builds still exhausted their requests. No flagged private files or substantial duplicate functions appeared in the offered libraries.
- Haiku left the calendar and game untouched in the first control and the game untouched in the second. In all three, the last response reached 3,000 output tokens without a tool call or final text. The harness reported completion. Investigate that signal separately before interpreting it as task success.

These are small, sequential probes with a single sample per cell. The result supports a short explanation of the automatic import view. It does not measure the benefit of maintaining a library over time or establish how often a provider ought to share.

## Independent grading

The [grader](../src/agex_lab/authoring.py) checks the saved visible answer and untouched input. For substantial tasks it also runs the CLI and imports the app against two hidden batches in fresh workspaces. It reconstructs a provider with just the offered package, verifies provenance against committed files, installs with `ws-lib`, and tests the installed API with peers disconnected. Removing the package from a separate copy must break the provider's app on both batches. The grader checks for a private marker, input bytes, sensitive filenames, hidden paths and repeated function bodies. These checks are heuristics. They cannot certify privacy or rule out every form of duplication.

All 44 turns across 36 trials replayed with identical grades on the final local SDK. We also recovered the same grades from 116 archived discovery answers and 44 install/update submissions from Rounds 6 and 7. The vendoring grader allows optional SDK commit and version fields while continuing to verify source and content digest. Regrading historical answers does not rerun the original agents.

The live tasks used unversioned packages. Separate [calendar fixtures](../tests/test_authoring.py) exercise both `pyproject.toml` and `commons.toml`. Both installed and ran offline. Adding a source-qualified dependency surfaced the same requirement through discovery and blocked an unsupported update without changing the installed manifest or pin. Authoring effort for those formats remains a Round 15 question.

## Cost of opening the commons

The [local disk probe](../src/agex_lab/commons_cost.py) compares draft nontainer `236c5a9` with the lazy view. Each provider also has a short description. Each operation creates a new view. The listing includes construction. Times are warm medians of five iterations, excluding cleanup. Memory is current Python allocation measured separately with `tracemalloc` while the view remains alive, excluding setup. Results depend on the local machine and store.

| Providers × payload per provider | Open ms, draft → lazy | Open MiB | List ms | List MiB |
| --- | ---: | ---: | ---: | ---: |
| 100 × 128 B | 75.675 → 0.040 | 0.322 → 0.003 | 76.144 → 12.496 | 0.314 → 0.393 |
| 10 × 100 files of 128 B | 50.303 → 0.010 | 0.894 → 0.002 | 51.676 → 7.707 | 0.893 → 0.321 |
| 10 × 4 MiB | 20.670 → 0.017 | 40.056 → 0.002 | 20.869 → 1.350 | 40.056 → 0.063 |

An unused view reads no provider payloads. First access still scans eligible heads and file names, reads descriptions and holds visible provider commits until close. With many tiny contributions those references can outweigh the saved payloads. Full revisions require reading the listing's contents. A crash can leave retained references behind. Test 1,000 providers, concurrent views, KV traffic and recovery before broad deployment.

## Reproduction

We used Python 3.13.5 and the [editable environment from Round 13](skill-recheck.md#how-to-rerun) with nontainer `cf92e7c`, Termish `927cb6d`, agex 0.18.0, Sandtrap 0.6.0 and MonkeyFS 0.3.1. Models were `openai-responses:gpt-6-luna` and `anthropic:claude-haiku-5-5`. Each turn allowed 12 requests and 3,000 output tokens per request. All usage reservations settled. The 284 requests cost an estimated **$0.18631**. The original 24 trials account for $0.12084.

Run from the lab root with that environment active and `PYTHONPATH="$PWD/src"`. These commands check imports, prepare fresh directories or audit matching saved ledgers offline.

```sh
python -m pytest -q tests/test_authoring.py tests/test_integration.py
python -m agex_lab.authoring_trial runs/new-authoring
python -m agex_lab.authoring_trial runs/new-demand --study demand
python -m agex_lab.authoring_trial runs/new-guided --study guided
python -m agex_lab.commons_cost
```

Only add `--live` to the [trial runner](../src/agex_lab/authoring_trial.py) for paid calls with provider keys. We used four workers for the original comparison and three for each control. The estimated spending target is $3 for the main study and $0.50 for each control set. Use a fresh directory when code changes. Raw traces, manifests and archives stay local under `runs/`.

For the original frozen manifests, use lab `94edb82` for `round14`, `6c3d71f` with module `agex_lab.authoring_demand` for `round14-demand`, and `77577e9` with `--study guided` for `round14-guided`. The current runner combines the three studies. For replay on a later SDK, compare the saved requests with `request(case, arm)` and call `audit(directory, study)` on the saved artifacts. The final SDK `ce6ff0c` renames a private field and clarifies the optional commons primer. The live experiments supplied their own primers.
