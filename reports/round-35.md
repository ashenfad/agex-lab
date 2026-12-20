# Round 35 · Finding the records and remembering a correction

[Plan](round-35-plan.md) · [Results by condition](round-35.csv) · [Per-turn grades and evidence timing](round-35-trials.csv)

## 35A · Finding the records

**Show one recursive listing example.** The only extra sentence in the example condition was “For a recursive file listing, try `ws-git ls -r cedar`.” It saved about a third of all model calls and almost half the input tokens. Exact file pointers in memory yielded similar savings without changing the primer. The experiment tested each independently. We don't know if combining them helps.

| Guidance | Correct fields | Strict | Model calls | Calls per turn, median | Input tokens | Task USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Directory pointers | 16/16 | 10/16 | 136 | 8 | 503,265 | 0.1649 |
| Directories and listing example | 16/16 | 16/16 | 88 | 4.5 | 269,037 | 0.1087 |
| Exact paths in memory | 16/16 | 14/16 | 89 | 4 | 296,650 | 0.1025 |

Each comparison pairs the same reader model, task and data block with a fresh history. The example used fewer calls in 14 of 16 pairs, tied once and used more once. Exact paths saved calls in all 16. Between those two interventions, exact paths won eight, tied twice and lost six. The winner in total calls switched between blocks. In block one, the example used 49 and the paths used 40. In block two they used 39 and 49.

| Reader | Directories | Example | Exact paths |
| --- | ---: | ---: | ---: |
| Sol, model calls across eight turns | 39 | 29 | 25 |
| DeepSeek, model calls across eight turns | 97 | 59 | 64 |

**The difference was how soon readers found the records.** All 16 directory-only readers tried a listing and 14 eventually attempted a recursive one. In a secondary analysis, the median model reply on which all required file contents had appeared in tool output went from 5 to 3 with the example and to 2 with exact paths. Sol answered on its very next call in all 24 turns. DeepSeek often continued exploring. For example, it had all four required Delta records by call 4 in one example trial, then inspected Commons, other sites and traces before answering on call 15.

All 48 turns exposed and cited the required records. The eight strict failures were DeepSeek replies that included prose around otherwise correct fenced JSON. This small comparison gives little reason to expect reliable machine-readable output from changing discovery guidance alone.

The tasks reuse [Round 34](round-34.md) with the separate dispatch scope in both blocks. The two staffing questions share data and vary the surrounding inventory. Each source now has a real scripted agex conversation and a verified trace index. The exact-path overview names every current record across all counters. It is the same for every task within a block. Its maintenance cost and susceptibility to stale paths are outside this test.


## 35B · Transferring a correction

**The procedure was easy to find. Readers still wanted the original evidence.** All 16 readers with a skill opened it. In 15 of those trials they then retrieved the user correction from the earlier conversation. Only one answer in that condition cited the skill by name in its sources array. Twelve cited a trace path.

In the earlier conversation the agent had counted 12 lamps on site. The user corrected it to account for two more in quarantine. The reusable fact was a supplier convention.

> Only Lark v2 excludes on-site quarantine from its opening balance. Lark v1 and Vale v2 include it.

The reminder supplied that sentence in memory. The authored skill contained the same sentence plus instructions for checking movements and commitments. Readers had to apply it to new shipments. For example, Port and Ridge both opened at 16, with four quarantined and three reserved. Port used Lark v2 and could promise 13 pumps. Ridge used Vale v2 and could promise nine drills. Only Port could satisfy a request for 12. Park tested the older Lark version. Mill tested releases, new quarantines and arrivals. Its decision flipped across the blocks.

All conditions included the same full file index, a static Commons hint and accessible source histories. The current guide mentioned an earlier reconciliation without giving the rule. The prompt asked readers to check established conventions. Both choices favor consulting history. There was only one skill available, and the correction was easy to locate in a three-turn source session.

| Delivery | Correct fields | Strict | Read correction | Model calls | Median calls | Input tokens | Task USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Overview | 16/16 | 15/16 | 16/16 | 158 | 7 | 628,274 | 0.1631 |
| One sentence | 16/16 | 16/16 | 15/16 | 130 | 7.5 | 470,020 | 0.1719 |
| Commons skill | 16/16 | 14/16 | 15/16 | 172 | 9 | 683,340 | 0.1741 |

The rule first appeared at median reply 6 with the overview and 3 with the skill. The reminder delivered it before the first call. The skill saved calls in three of 16 matched comparisons against the overview, tied in three and cost extra in ten. The reminder saved calls in six, tied in seven and cost extra in three. Calls declined in aggregate for both reminder blocks (81 to 69 and 77 to 61), but the distribution matters.

| Reader | Overview | One sentence | Commons skill |
| --- | ---: | ---: | ---: |
| Sol, model calls across eight turns | 51 | 53 | 62 |
| DeepSeek, model calls across eight turns | 107 | 77 | 110 |

DeepSeek accounted for the reminder's aggregate savings. Sol's effort barely changed. The small difference in dollar totals went in the opposite direction to aggregate calls. The models have different prices, and input totals include cached and repeated context. We should avoid using call count alone as a cost proxy.

All three strict misses involved extra prose around DeepSeek's JSON. In one of those trials, DeepSeek piped the Port opening export through `cat -A`, which appended a dollar sign to each line. The frozen full-text check missed the CSV even though manual inspection confirmed the record and the correct arithmetic. The original evidence and strict grades stand. The other 47 turns had the full records and the supplier rule in context.

## What this shows

The readers handled the supplier and version boundaries in all 48 turns. All had access to the earlier correction. This tests alternative ways to deliver an available rule. It cannot tell us how many readers would have failed without access to history. In particular, the perfect business scores leave little room to measure a better procedure here. We did not test autonomous skill generation, selection among many skills or stale guidance.

## Friction and the next comparison

In 35A, one reader tried a nonexistent trace path under a project subdirectory. In 35B, ten of 48 readers saw at least one missing trace path in tool output, eight DeepSeek and two Sol. The sessions had valid traces. A common guess was to append `.md` to the run ID, missing the directory and `run.md` inside it.

In a manual read of the 24 Sol debriefs for 35B, 22 proposed linking guidance to its supporting evidence and two asked for copyable paths in the trace index. These are repeated responses from the same model to similar tasks. DeepSeek's suggestions were more varied. They included communicating the trace layout, making Commons files easier to open, and providing familiar shell and Git syntax. For example, a reader confused the session `.memory` with the contribution `memory`. Some suggestions involved features already available, including recursive listing.

I would teach one recursive listing example wherever readers already learn to inspect peer files. Include a few exact file pointers for high-value records when the curator can maintain them. Measure the maintenance overhead before expanding that into an exhaustive index.

For the next trial, hold the short reminder fixed. Compare it alone and with a direct citation. Test each delivery method with both a current rule and one superseded by a later correction in the source. Measure rule verification, resolution of contradictory evidence, and time to first authoritative record. An example from the first local seed follows.

```sh
ws-git show cedar@883c1d4a42999e06341f7e4455cb0cf836b0b261:.trace/runs/002-ef63bc0d/run.md
```

The command was checked against a copy of that seed. The equivalent in block two also retrieved its correction. Generate the citation from each new store's actual commit and run IDs. A pinned citation documents what was said at that revision. It cannot establish whether the rule still applies.

## Costs and reproduction

| Study | Task calls | Task USD | Debriefs | Debrief USD |
| --- | ---: | ---: | ---: | ---: |
| 35A | 313 | 0.37612 | 48 | 0.15810 |
| 35B | 460 | 0.50905 | 48 | 0.23153 |

**869 calls, $1.27480 in the lab ledger** against a single $6 ceiling. All 96 tasks completed, with a maximum of 22 calls in one turn. Each had a separate tool-free debrief after scoring. No reservations remained. All 562 DeepSeek calls used reported OpenRouter costs. Sol charges are estimated from reported token usage. The 40-call limit, 500,000-byte context guard and no-compaction setting stayed in effect.

The [frozen experiment](../src/agex_lab/round35.py) used local lab commit `5ee477d`, Nontainer `209b452` and agex 0.18.2. Models were OpenAI `gpt-6.1-sol` and OpenRouter `deepseek/deepseek-v4.1-flash-1214`. Model requests included synthetic workspace material. Stores, messages and debriefs remain in ignored local storage. See [offline reproduction](../docs/replay/memory.md#round-35-with-commons).

The [original grading](../src/agex_lab/round35_audit.py) checks fields and types, source citations, full record text, and the presence of an explanation. It does not grade every claim made in the explanation. The [secondary analysis](../src/agex_lab/round35_review.py) counts assistant replies until evidence appears and reconciles feedback costs. Command matches count attempts and text matches count exposure. Neither demonstrates causal use.
