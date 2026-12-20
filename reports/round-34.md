# Round 34 · Does a shared procedure earn its keep?

[Plan and amendment](round-34-plan.md) · [First block](round-34-first.csv) · [Second block](round-34-second.csv)

**Keep peer skills browsable. Leave the catalog opt-in.** The procedure reached readers in 23 of 24 inventory tasks where it was available, and also in 6 of 8 unrelated staffing tasks. The inventory evidence was good enough for readers to solve even the hardest case unaided. The main opportunity appears to be finding the right records faster and deciding what is in scope.

The original trial used the standalone `SharedSkills` mount. [Current replays](../docs/replay/memory.md#round-34-with-commons) use Commons. The numbers here describe the original trials only.

## What readers saw

Each fresh reader got the same short workspace overview via a real additions watch. It pointed to four project directories. For each model and task, we cloned one store four times and randomized the order of these conditions.

- **A** used the overview alone.
- **B** added one sentence to memory. “Check what the local ledger already includes before adjusting for repairs or reservations, and report physical and promiseable counts separately.”
- **C** added a mounted, manually authored [stock-check procedure](../src/agex_lab/round34_world.py) to A. The static hint described how to browse peer skills.
- **D** added a single catalog entry to C, using the SDK's bounded user-context catalog. It identified the procedure and where to find it.

No task asked readers to look for a skill. A and B had no skill author in their store. The specimen skill contained no site, filename, or expected number. No curator wrote or selected the skill. These are first-use trials with one available skill.

## What changed between blocks

Bay counted units on the floor. Hill counted units owned, including those away for repair. The two businesses reported the same inventory balance in each block. Confirmed orders still on site counted physically and blocked a new promise. Both customers wanted 12 units.

Delta's frozen export reported free stock in pairs at 10 a.m. Its service and order logs used individual units. A revision replaced an earlier order quantity, a collection removed a held unit, and a paid option placed before 11 a.m. started blocking stock at 11. The noon cutoff excluded two later changes. A customer wanted ten units.

| Site | First physical | First free | Second physical | Second free |
| --- | ---: | ---: | ---: | ---: |
| Bay | 17 | 13 | 19 | 14 |
| Hill | 14 | 10 | 15 | 10 |
| Delta | 15 | 9 | 17 | 10 |

For example, in the second block Delta had ten free units at opening, four held for customers and two caged. One left with a customer and two returned from service, giving 17 physically present. Subtract the one still caged and six held for customers. All ten requested units were available.

**The first block exposed a flaw in the scenario.** The staffing control used a rota with an unmet minimum at Delta and Hill. The rule never established whether short staffing stopped pickups. In A, both Delta readers and DeepSeek at Hill calculated the right inventory balance in their explanations, then returned zero promiseable units because of staffing. All three customers wanted more than the available stock anyway. Even some answers with the expected numbers had dubious explanations. DeepSeek's B answer at Hill pooled staff from different sites.

After seeing this, I used the proposed second block to give the rota an explicit scope. It applied to a separate dispatch desk and had no effect on rentals. I also changed the inventory balances and orders, including a Delta request that could now be filled exactly. The prompt, overview, reminder, catalog and skill stayed the same. Compare arms **within** blocks. The amendment and changed data rule out attributing a difference between blocks to staffing alone.

## Outcomes

Each inventory row covers six fresh readers, one per model and site. **Strict** requires the requested answer fields, the expected source references, full source text visible in tool output and a nonempty explanation. One surrounding JSON fence is allowed. **Fields** also checks a single fenced JSON object if the reader put prose around it. This secondary diagnostic preserves the original grade. It checks values and types without correcting any number. **Read** means the skill body appeared in tool output. It does not prove the procedure affected the decision.

| Block | Inventory condition | Strict | Fields | Read | Model calls | Tool calls |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | A · overview | 3/6 | 3/6 | — | 46 | 54 |
| 1 | B · reminder | 3/6 | 6/6 | — | 52 | 69 |
| 1 | C · browse | 5/6 | 6/6 | 6/6 | 53 | 47 |
| 1 | D · catalog | 5/6 | 6/6 | 6/6 | 57 | 64 |
| 2 | A · overview | 6/6 | 6/6 | — | 43 | 38 |
| 2 | B · reminder | 3/6 | 6/6 | — | 44 | 47 |
| 2 | C · browse | 6/6 | 6/6 | 5/6 | 45 | 40 |
| 2 | D · catalog | 6/6 | 6/6 | 6/6 | 62 | 73 |

**The reminder has a real formatting caveat.** All six DeepSeek inventory replies in B contained the expected values but surrounded their JSON with additional prose. Sol passed all six. If a program expects a single JSON object, B was the least reliable of these options in this small sample. Across all tasks, extra prose accounted for nine of the twelve strict failures. All nine were DeepSeek replies. A schema-constrained response would let a future trial isolate arithmetic from response formatting.

**The catalog did little here.** In the second block, the one reader that skipped the skill in C answered Bay correctly in four calls. Its paired D reader opened the skill and took 19 calls. That one comparison accounts for 15 of the 17 extra inventory calls in D compared with C in this block. With a single obvious directory and few repetitions, the size of this difference is fragile. The catalog's value with many skills remains open.

**Staffing was an intentional distraction for the skill.** Each block had eight staffing-only questions. All 16 returned the correct business fields and 15 met the strict rubric. In the first block, DeepSeek opened the stock skill in both C and D while Sol skipped it in both. In the second block, both models opened it in both conditions. Staffing-only A/B/C/D used 13/20/16/23 model calls in block one and 13/13/15/20 in block two. Opening an irrelevant skill did not produce an observed wrong staffing decision.

**Every decision was right once the JSON was located.** All 64 readers saw the source records, cited the expected files and made the right yes/no call. Three returned the wrong promiseable count against our inventory rubric. The second Delta case happens to have equal opening and closing free stock. I checked all eight explanations and each accounted for the later changes. Even so, a tougher next case should make that shortcut fail.

## Where the work went

Sol used 177 model requests for 32 tasks. DeepSeek used 358. Both completed every turn without hitting the 40-call allowance. In the 12 stock tasks per arm across both blocks, browse-only used 98 requests against 119 with the catalog. DeepSeek accounted for the increase (62 to 85) while Sol went from 36 to 34. Cost was close at $0.1237 and $0.1258 respectively. The catalog increased total reported inventory input from 344,894 to 541,301 tokens across the full conversations, including repeated and cached context. This comparison cannot isolate the overhead of the entry itself.

Two repeated sources of friction deserve a separate test.

- **Listing files.** The primer explained how to open a named file but omitted recursive listing. Twenty-five of 32 DeepSeek debriefs mentioned `ws-git ls` or `ws-git ls-tree`. Some asked for a capability already available through `ws-git ls -r SESSION`. Sol repeatedly suggested an index of authoritative records with a brief scope note.
- **Missing traces.** The lab primer pointed to `.trace/index.md` but these synthetic sessions were populated directly with files. They had no conversations. In 37 of 64 trials a tool result mentioned a nonexistent trace path. This fixture inflated discovery work. Model comments are qualitative and repeated complaints may reflect this one construction.

Before testing curator authorship, I'd hold the business facts and reader histories fixed and compare today's directory pointers with one recursive listing example and with exact file pointers in memory. Use real scripted histories or drop the empty trace hint in every condition. Keep the same cutoff question but add a decision that depends on a local exception learned in earlier work and absent from the current file guide. Publishing a useful procedure is worth testing once an authored version improves transfer on unseen data.

## Audit and reproduction

The first block used local commit `4e92280`. The second used `69e9f89`. Both used agex 0.18.2 with the combined local SDK at `52f5f46` (same tree as merged `99d3afd`). The data remained local apart from model requests to OpenAI for `gpt-6.1-sol` and OpenRouter for `deepseek/deepseek-v4.1-flash-1214`. Grading ran before the tool-free debriefs. Each expected file was reopened in a separate verifier workspace. The audit checks the required records and citations, leaving additional claims to manual review.

| Block | Scored turns | Model calls | Task USD | Debriefs | Debrief USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | 32 | 280 | 0.31046 | 32 | 0.15104 |
| Second | 32 | 255 | 0.26293 | 32 | 0.14907 |

The second ledger contains all 312 first-block requests as an exact prefix. **599 calls, $0.87350 total** including all 64 debriefs. No outstanding reservations. Sol charges use the lab's token-price estimate, DeepSeek charges use reported gateway costs. The $6 cap, 40-call task limit, 500,000-byte context guard and disabled compaction remained unchanged.

Use lab commit `60aee17` and the SDK above to replay the original scripted harness in fresh directories. The script intentionally supplies the expected answers during rehearsal. The CSVs linked above contain live measurements.

```sh
python -m agex_lab.round34 runs/first
python -m agex_lab.round34 runs/first --feedback
python -m agex_lab.round34 runs/second --repeat-of runs/first
python -m agex_lab.round34 runs/second --feedback
python -m agex_lab.round34_review runs/first runs/first/diagnostics.csv
python -m agex_lab.round34_review runs/second runs/second/diagnostics.csv
```

A paid run requires explicit `--live` on all four trial and feedback commands. To inspect outcomes without new calls, run only the review export against existing stores. The lab keeps stores, raw traces, debriefs and spending ledgers under ignored `runs/`.
