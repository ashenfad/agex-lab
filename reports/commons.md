# Round 4 · Who contributes to a commons, and who uses it?

**Give agents a reason to share, a directory to search, and a path they can read.** Eight initial turns produced no listings. A separate review of the same work produced four. When consumers had both interfaces, they used the directory in 36/36 discovery trials and read files through the mount in 7/36. A short tip about copying modules helped them run the code they found.

This is an exploratory lab study with GPT-6 Luna and Claude Haiku 5.5. The initial producer and discovery trials were planned. We added the review turn after observing an empty commons and the import tip after seeing sandbox errors. We kept the original grades for both comparisons.

## 4A · Producing contributions

Each model built a calendar planner, platformer simulation and expense tracker and completed a one-off headcount report. Each task had a machine-checked JSON answer. The planner also asked for an offset formatter and the game for an animation helper. The grade covers the requested JSON only. We gave each producer this [primer](../src/agex_lab/commons.py) alongside the normal workspace instructions.

> When something you build would be useful to other projects, you can share it in shared/&lt;name&gt;/ with a short ABOUT.md explaining what it does and how to use it. Include the reusable files there. Other sessions see these directories read-only under /commons/. Group related capabilities together. Make another listing only if someone might use it independently. Leave private and project-specific data out. Most one-off tasks need no listing.

All eight answers were correct. Both platformer turns reached the 12-call limit after writing the answer. The other six completed. Nobody wrote anything to `shared/`.

We froze the eight trees and restored each producer's own conversation and files for a [second turn](../src/agex_lab/commons_review.py). We asked it to review the work, share anything another project might find useful, and preserve the result. We explicitly allowed sharing nothing. Agents chose the groupings, names, documentation and code without seeing the consumer tasks.

| Project | Luna after review | Haiku after review |
| --- | --- | --- |
| Calendar | `calendar_slots` | Skipped |
| Platformer | `platformer_sprite_helpers` | `platformer-core` |
| Expenses | Skipped | `pocketslip-expense-tracker` |
| Headcount | Skipped | Skipped |

Haiku considered its calendar code easier to rewrite than adapt. Luna viewed the file-based expense tracker as project-specific. The other model shared a usable implementation of each. Both grouped collision and animation helpers together. Each listing contained one Python file and a short usage guide. All eight original answers survived. No listing contained the synthetic private marker or copied project inputs. This narrow check says little about other privacy risks.

**Implication.** Keep multiple listings possible. We saw no fragmentation, though these were small projects and no live producer chose to make two listings. A review can be a separate task for an ordinary agent. This experiment cannot tell us whether a stronger initial instruction, more time or the explicit second request mattered most.

## 4B · Controlled discovery

We repeated [Round 2's six discovery cases](discovery-interfaces.md) with both models at 8, 40 and 200 entries. Each cell below contains 12 trials. Within each matched group, all four conditions used the same generated names, summary, keywords, entry point, usage notes, code, IDs and six-call limit. We shuffled condition order with seed 113. Each trial started in a new store. The prompt required just a JSON array of the smallest sufficient set of **session IDs**. One task required two IDs and another required an empty set.

The directory had `ws-sessions ls`, `info`, ranked lexical `search` and JSON output. The read-only mount had `/commons/<name>/ABOUT.md`, code and a synthetic `.source.json` recording session and original path. All arms could inspect the same trees with `ws-git`. The overview was a fixed paragraph naming broad domains, without IDs or paths. The controlled listings used descriptive names derived from the summaries. Real authors might choose shorter or less revealing names.

| Discovery condition | 8 | 40 | 200 | Exact | Tool actions | Input tokens | Est. USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Directory | 12 | 11 | 11 | 34/36 | 73 | 474,579 | 0.04832 |
| Commons | 12 | 10 | 12 | 34/36 | 138 | 885,112 | 0.08268 |
| Both | 12 | 12 | 12 | 36/36 | 78 | 568,815 | 0.05513 |
| Commons + overview | 11 | 11 | 12 | 34/36 | 128 | 689,115 | 0.06736 |

- **The directory was the usual starting point.** Every combined trial invoked it, including 27 ranked searches. In 18 trials a terminal command also mentioned `/commons`. Seven read mounted bytes. Listing names alone produces no file read. A recursive scan counts as a read even if the model sees only a few matches. One scan touched all 600 files across 200 listings.
- **The shell and grading convention mattered.** At least one loop was refused in 28/36 commons trials, 24/36 with the overview, 2/36 with both and 1/36 with the directory. The commons alone led to reads of provenance files in 35/36 trials. Returning session IDs inherently favors the directory. A consumer using a mounted script may never need to resolve its ID. We cannot allocate the extra actions between these causes.
- **The perfect score is a weak reason to prefer both.** Three failures were unfinished turns, two were correct arrays followed by extra prose, and one returned the right importer's directory name instead of its ID. Allowing trailing prose raises the directory and commons to 35/36 each. At 200 entries, terminal truncation appeared in 9/12 directory and 8/12 combined trials, versus 2/12 commons and 1/12 with the overview.

The [projection](../src/agex_lab/commons_view.py) treats a nonempty `shared/<name>/ABOUT.md` as opt-in and includes the directory's other files. The renderer takes a host-supplied collection of eligible top-level sessions. It reserves literal names, assigns numeric suffixes in stable session order and then omits the viewer. Offline tests cover delegates, multiple listings, provenance, self-exclusion and collisions. In the live trials the lab supplied synthetic top-level sessions. There was no production registry or live delegation.

## 4B · Handoffs using the producers' actual files

Each consumer got fresh inputs for the three reusable tasks. For each producer model we exposed just that model's frozen contributions, then compared against an isolated run of the same task. This gives 12 pairs, including two isolated repetitions per consumer and task. The prompt asked consumers to use suitable shared code if available and otherwise solve directly. We gave them no producer histories or private trees.

| Condition | Correct | Tool actions | Estimated USD |
| --- | ---: | ---: | ---: |
| Isolated | 12/12 | 35 | 0.01047 |
| Commons | 12/12 | 50 | 0.01742 |

**On these small tasks, sharing cost extra work without improving correctness.** Four of the twelve mounted trials had no matching contribution. Of the eight with a match, six read the Python source and four ran a shared implementation, including one locally edited copy. Two consumers rewrote the logic after failed imports. Haiku solved the calendar and expense cases directly after listing the available directories.

### A small teaching experiment

Four consumers tried to change `sys.path`. We replayed all eight matched opportunities, including successes, with [one addition to the primer](../src/agex_lab/commons_tip.py).

> Inspect shared code before using it. For a module, copy the .py file into your working directory with cp and import it there. For a command-line script, run python /commons/&lt;name&gt;/script.py in the terminal. sys.path is unavailable.

| Consumer | Producer | Project | Original behavior | With tip |
| --- | --- | --- | --- | --- |
| Luna | Luna | Calendar | Copied and imported | Copied and imported |
| Haiku | Luna | Calendar | Solved directly | Solved directly |
| Luna | Luna | Game | Copied and imported | Copied and imported |
| Haiku | Luna | Game | Rewrote after errors | Copied and imported |
| Luna | Haiku | Game | Rewrote after error | Ran mounted script |
| Haiku | Haiku | Game | Ran mounted script | Ran local copy |
| Luna | Haiku | Expenses | Edited copy and ran it | Ran local copy |
| Haiku | Haiku | Expenses | Solved directly | Solved directly |

| Matched trials | Correct | Read shared code | Ran shared code | Tried sys.path | Tool actions | Est. USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 8/8 | 6/8 | 4/8 | 4/8 | 40 | 0.01369 |
| With tip | 8/8 | 6/8 | 6/8 | 0/8 | 31 | 0.00968 |

Execution classifications come from manually checking calls, outputs and saved files. A claim of reuse alone was insufficient. In two tipped trials Luna still hit a restricted `sys` import in `run_python` and succeeded by running the entry point through terminal Python. These examples suggest teaching producers to keep command-line imports inside the entry point and to document one tested invocation.

## What to try next

Keep a compact directory alongside ordinary files in the lab. Try a project where the previous implementation encodes rules the consumer cannot cheaply reconstruct. Grade the working result and measure actual code use. For a future watch trial, keep the commons mounted in both conditions while varying change notices, and track stale references when a collision changes a rendered path. This round did not test watches.

## Accounting

[Local reproduction](early-studies.md#round-4--the-commons) uses 192 turns including both exploratory follow-ups. All grades reproduced offline. Five turns reached their call limit. Luna made 408 provider requests (estimated $0.10843) and Haiku made 387 ($0.22507). All 795 reservations settled for an estimated **$0.33350**. Costs use the lab's existing token estimates and exclude local compute. There was one observation per matched discovery condition. Small differences may disappear on repetition.
