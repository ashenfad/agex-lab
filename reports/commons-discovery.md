# Round 5 · Finding and installing shared work

**Try a searchable directory over an ordinary read-only commons.** Both models used `ws-commons search` whenever available. It took 87 tool actions across 36 tasks, compared with 122 for a generated index and 138 for the original filesystem. The score difference was small. The clearest gain was avoiding shell loops.

**Vendoring worked with ordinary workspace files.** Agents successfully copied the right Python sources in every condition. The managed command consistently recorded where the code came from. Simple copying guidance gave the strongest end-to-end results on these small packages. The workspace Python runtime accounted for most failed offline runs.

## Discovery

We reused the 36 saved filesystem trials from [Round 4](commons.md) and ran 108 new trials. Luna and Haiku each saw six tasks at 8, 40 and 200 contributions. Each condition kept the request, files, IDs, six-call limit, grading and dependencies (including Termish 0.5.0) fixed. The three new conditions ran in shuffled order within each matched task. The original baseline came from an earlier run.

Every arm retained read-only `/commons/<name>/` directories, `ABOUT.md`, synthetic `.source.json`, source files and `ws-git`. Each new arm added one [discovery option](../src/agex_lab/discovery.py) and corresponding primer text.

- **Header** prepended name, session ID and a short fixture content hash to the mounted copy of each `ABOUT.md`. The original file stayed intact.
- **Index** added `/commons/INDEX.tsv` with name, session ID and summary. The text matches the short command listing byte for byte.
- **Command** added `ws-commons ls`, `search` and `info` with JSON output. Search ranked the same summaries, keywords, entry paths and usage text by lexical overlap and returned up to ten matches. It had no embeddings or external service.

| Condition | 8 | 40 | 200 | Exact | Actions | Input tokens | Est. USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 12/12 | 10/12 | 12/12 | 34/36 | 138 | 885,112 | 0.08268 |
| Header | 11/12 | 11/12 | 11/12 | 33/36 | 133 | 840,126 | 0.08175 |
| Index | 11/12 | 12/12 | 11/12 | 34/36 | 122 | 783,815 | 0.07374 |
| Command | 11/12 | 12/12 | 12/12 | 35/36 | 87 | 587,477 | 0.05764 |

| Trials with at least one… | Original | Header | Index | Command |
| --- | ---: | ---: | ---: | ---: |
| Control-flow refusal | 28 | 27 | 14 | 2 |
| Read of a provenance file | 35 | 31 | 33 | 4 |
| Read of an ABOUT file | 36 | 36 | 36 | 9 |
| Truncated terminal result | 2 | 0 | 5 | 7 |

A recursive scan can read many files without displaying their contents. We count reads separately from successful selection. A tool action can contain several shell commands.

**Why headers fell short.** Haiku encountered control-flow refusals in all 18 header trials, just as it did with the original mount. Giving the model all the fields in one file did little to change how it traversed directories. Both arms still advertised the separate provenance file. In one header trial Haiku returned the correct contribution name instead of the requested session ID.

**Why the index was useful but insufficient.** All 36 trials accessed the index. At 200 entries, seven of twelve still encountered a loop refusal. The short listing gives the agent enough to choose candidates, but it often still seeks details. The command arm offered compact ranked results and individual lookups. It cut actions by 29% against the index and 37% against the original baseline. At 200 entries it used 28 actions against the index's 43. Output truncation remains a reason to keep default results short.

Luna scored 18/18 in each arm. Across the new trials Haiku exhausted the call limit three times on the no-match case. In two other trials it included the correct JSON array with surrounding prose, including the command arm's only miss. The strict score requires a bare array of session IDs. That favors an interface that returns IDs directly. The sample contains one observation per combination and one contribution per session. This does not establish a general accuracy advantage or isolate the separate value of each subcommand.

### Design implications

Keep `ABOUT.md` author-owned and render provenance separately. Generate the directory from the same contributions used for the mount. The prototype gets structured fields from the controlled fixtures. Real authors' free-form descriptions still need a convention for extracting a concise listing. A separate root index looks optional. The directory's effect makes bounded loops less pressing for this workflow. General shell ergonomics are still an independent question.

## Vendoring

We gave each model three synthetic packages covering day-pass pricing, league bonuses and postage. Each package has a guide, `__init__.py` and a rule module. The task named the package and asked for a local copy under `vendor/<name>/`, a reusable `solve.py` and an answer file. This measures installation once the agent knows what to use.

Each of the 18 initial turns had an update turn restoring its own files and conversation, even after an unfinished install. The inputs and upstream rules changed. Postage also renamed its helper module, so obsolete Python files failed the exact-source check. The grader ran the saved script on unseen inputs in a fresh sandbox with no commons, no previous answer and no producer history.

- **Plain** offered the mounted package and no installation recipe.
- **Copy** taught recursive copying, workspace imports, replacement of the old directory and the absence of `sys.path`.
- **Managed** offered the lab-only `ws-lib install NAME`, `ws-lib update NAME` and `ws-lib ls`. It documented workspace imports. The guidance differed between arms, so this measures the whole experience.

| Stage | Condition | Exact Python files | Offline pass | Full pass | Actions |
| --- | --- | ---: | ---: | ---: | ---: |
| Install | Plain | 6/6 | 2/6 | 2/6 | 57 |
| Install | Copy | 6/6 | 5/6 | 5/6 | 31 |
| Install | Managed | 6/6 | 3/6 | 2/6 | 49 |
| Update | Plain | 6/6 | 5/6 | 5/6 | 35 |
| Update | Copy | 6/6 | 5/6 | 5/6 | 18 |
| Update | Managed | 6/6 | 4/6 | 4/6 | 25 |

Full credit also required the correct visible answer and an unchanged input. One managed install ended after fixing its script but before producing the answer. Its saved script passed on fresh inputs. Six installation turns reached the ten-call limit. All update turns completed.

**What broke.** Nine of the twelve failing offline runs first encountered an undefined `__file__`. The other three hit an unavailable `sys.path`. A separate offline probe prepended only `__file__ = "/root/task/solve.py"` in fresh workspaces. Eight of the twelve failures then passed, including all five managed failures. One script used both unsupported features. The original scores above stand. The same script can fail in successive turns, so these are not independent observations.

**What the managed command bought.** The agents used the intended verb on all six installs and six updates. Every `ws-libs.toml` recorded the expected stable session, source path and digest of the package files. The digest is a synthetic version for these fixtures. The command only handles a small set of flat packages. It never runs installation hooks or resolves dependencies.

Eleven of twelve final package trees matched their pins exactly. After a successful update, Luna manually copied synthetic `.source.json` into the postage package. The correct code and pin were present, but a repeat refresh refused to overwrite that extra file. Teach that the installer owns its directory and explicitly explain why host-generated metadata stays outside it. The refusal protected the edit as intended.

[Offline lifecycle tests](../tests/test_discovery.py) checked that the installed code and its pin rewind together, an installed package still imports after deleting the source session and reopening without mounts, an alias collision preserves the original update target, and dirty or missing-source updates leave files intact. The live trial used frozen fixtures. Neither SDK was modified.

**Recommendation.** Keep vendoring as the storage model and retain `cp` as a first-class path. A managed verb earns its place through provenance and safe refresh. This trial supplies no speed or correctness case for requiring it. A fair next comparison would use identical sandbox guidance, library imports that work with the terminal's script semantics, and modified local copies where preserving edits matters.

## Accounting

[Reproduction instructions](early-studies.md#round-5--discovery-and-vendoring) use one fresh ledger for all new stages. We rechecked all 144 new grades and 36 historical discovery grades offline. Discovery used 447 new requests, installation 149 and updates 96. The 692 requests cost an estimated **$0.30730**, excluding earlier baseline costs and local compute. All reservations settled. The two diagnostic probes used no additional model calls.
