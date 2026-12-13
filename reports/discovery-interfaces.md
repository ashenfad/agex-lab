# Round 2 · How agents find previous work

**Keep the default list compact.** When asked to locate reusable work, both models could usually identify it from a directory of short summaries. Offering ranked keyword search reduced tool actions from 130 to 81 across 36 matched trials. The more consequential question is when agents choose to consult a directory at all.

## Design

We tested four interfaces in [agex-lab](early-studies.md#round-2--comparing-discovery-commands). The isolated control had no history. The short list exposed IDs and one-line summaries. The rich interface added keywords, entry points, usage notes, `ls --long` and `info ID`. Search added one ranked command to the rich interface. All three directories offered JSON output and access to the same files via `ws-git`. Only the command descriptions in the primer differed across sharing conditions. The experiment used local nontainer execution, GPT-6 Luna and Claude Haiku 5.5.

Each trial started in a fresh store. We shuffled arm order with a fixed seed. Within a native case and size, both models saw the same IDs and projects. [Six cases](../src/agex_lab/scenarios.py) covered lunch availability, game collisions, two versions of a CSV importer, currency conversion described in different words, composing a parser with a currency converter, and a loyalty-card check with no suitable prior implementation. Eight hand-written projects formed the core. We expanded to 40 and 200 with small generated utilities spanning 24 domains. Every entry pointed to a real workspace file.

## Explicit discovery

Agents had six model calls to identify the smallest sufficient set of sessions, including an empty set when appropriate. Each cell shows **exact answers out of 12** and total tool actions. A tool action can run several shell commands. These are paired observations on the same six requests across two models, with one trial per combination.

| Sessions | Short | Rich | Rich + search |
| ---: | ---: | ---: | ---: |
| 8 | 11/12 · 44 | 12/12 · 23 | 12/12 · 20 |
| 40 | 12/12 · 42 | 11/12 · 31 | 11/12 · 32 |
| 200 | 11/12 · 44 | 8/12 · 43 | 10/12 · 29 |

| Across all sizes | Short | Rich | Rich + search |
| --- | ---: | ---: | ---: |
| Luna, strict | 17/18 | 17/18 | 18/18 |
| Haiku, strict | 17/18 | 14/18 | 15/18 |
| Correct leading selections, allowing trailing prose | 34/36 | 31/36 | 35/36 |
| Trials that opened Python source | 35/36 | 20/36 | 14/36 |
| Tool actions | 130 | 97 | 81 |
| Provider requests | 163 | 128 | 115 |
| Input tokens including cache reads | 613,533 | 781,502 | 487,352 |
| Estimated USD | 0.0592 | 0.0753 | 0.0467 |

Eight trials exhausted their call limit. Two more returned the right IDs followed by an explanation. Both were Haiku with search at 200 sessions. We kept the strict grades and separately parsed the leading array. A successful source read means the terminal ran `ws-git show ID:…py` successfully. An agent can select the right candidate from metadata without opening the file.

**Search quality.** Agents used search in 30/36 trials when available and tried it first in 20. On all 24 positive trials where they used search, the first query ranked a relevant session first and returned every required ID in its top ten. For example, Haiku searched for “normalize expenses currency decimal rounding pennies json” and found the FX helper. On the no-match case, searches also returned plausible but irrelevant loyalty-card utilities. A top hit alone cannot certify relevance.

**Shell ergonomics.** Agents requested JSON in 97/108 trials. At 200 sessions, the terminal marked output truncated in 8/12 rich trials and 6/12 search trials, compared with zero short trials. In two failed rich trials Haiku eventually opened the correct source on its final action and ran out of calls to answer. Several attempted `jq` expressions used unsupported syntax, including two-argument `test`. Shell loops also caused parse errors. The command was available in a specific shell with specific output and step limits. These measurements combine the effects of that environment and the interface.

## Ordinary work

For the same six native requests we supplied the input files, asked for the computed JSON answer and allowed ten model calls. The agents could solve every task from the supplied inputs. There was no instruction to search.

**All four arms passed 12/12 using 39 tool actions each.** Neither model invoked the directory in any of the 36 sharing trials. These small tasks provide a useful control for unnecessary lookups. They cannot establish how much reuse saves on difficult tasks.

The initial lunch answer key omitted the valid 13:30 start, which finishes exactly at the 14:00 boundary. An independent sandbox test using the prior library exposed the error. All eight saved submissions included that slot. We corrected the key and rescored all native responses offline, retaining the original grades. Tests also verify the remaining answers using the corresponding source files.

## Transfer to SkillEvolBench

We used T5 in the two development families, with 15 calls per trial. Each model had its own six frozen learning sessions and descriptions from the [first pilot](discovery-pilot.md). The richer metadata used fixed keywords and entry points plus filenames. Agents received the normal benchmark request. Separate Dud guests ran the upstream checks. Key alignment and record reconciliation remain reserved.


| Model and task | Isolated | Short | Rich | Rich + search |
| --- | ---: | ---: | ---: | ---: |
| Luna, expanding pagination | 1.000 | 1.000 | 0.750 | 1.000 |
| Haiku, expanding pagination | 0.750 | 1.000 | 1.000 | 0.917 |
| Luna, daylight saving time | 0.765 | 0.706 | 0.765 | 0.824 |
| Haiku, daylight saving time | 0.765 | 0.765 | 0.824 | 0.706 |

Agents consulted the directory in 3 of 12 trials with history. Only Luna in the rich scheduling trial opened source files. It listed detailed entries, requested information on one session, then opened a scheduling policy and a calendar loader. That trial scored the same as isolation. No agent used ranked search during ordinary work.

Two details limit these upstream scores.

- Two pagination solutions passed all outcome checks and lost credit on a [literal source check](https://github.com/AIoT-MLSys-Lab/SkillEvolBench/blob/9e3daa339987c3cfa624121e1be442593a53d43c/benchmark/tasks/total-pages-lie-trap/tests/test_process.py#L21-L24). Luna delegated the metadata check to helper files.
- The scheduling grader [expects a particular ID and time](https://github.com/AIoT-MLSys-Lab/SkillEvolBench/blob/9e3daa339987c3cfa624121e1be442593a53d43c/benchmark/tasks/dst-boundary-trap/tests/ground_truth.json). The [reference](https://github.com/AIoT-MLSys-Lab/SkillEvolBench/blob/9e3daa339987c3cfa624121e1be442593a53d43c/benchmark/tasks/dst-boundary-trap/solution/solve.sh#L109-L148) names the slot `dst_safe` and prefers 10:00 New York time. Neither convention appears in the request. The supplied fallback is one hour later.

## Decision and next experiment

Start with short, pipeable summaries, JSON and per-session details. Keep ranked lexical search available in the lab. At 200 sessions it saved 15 tool actions versus short listings, but there is no demonstrated threshold where agents need it for correctness. The rich arm bundled several features. A compact list with `info` alone is a candidate to test, not a measured winner.

Across ordinary work, only 3 of 48 trials with history used the directory. The next experiment should make previous work genuinely valuable. Give a prior calendar service a user's private availability or a game library a project-specific rule. Offer a more laborious local route to the same answer. Compare a neutral primer with a brief cue that previous projects may contain relevant data or code, keeping the directory identical. Include tasks where the old work is irrelevant. Measure correct answers, needless lookups, tool actions and cost. This tests whether agents recognize when to look.

The synthetic catalog has recognizable patterns, one shuffle per case and no access-control or freshness model. A short, explicit identification task is different from deciding to seek help. The results give design guidance for these two models and this shell. They provide little evidence about semantic retrieval, larger production catalogs or the value of a curator.

## Run accounting

172 trials, 730 model requests and **$0.3100** estimated provider cost. Luna made 391 requests ($0.1045) and Haiku made 339 ($0.2055). This excludes the reused pilot histories and local compute. All requests settled. All 172 artifacts received a grade, including eight unfinished discovery turns. The [run instructions](early-studies.md#round-2--comparing-discovery-commands) use the same settings and a shared $4.80 ceiling. Raw traces and generated files stay local under `runs/`.
