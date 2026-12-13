# Round 8 · An evolving ecosystem

**A returning agent could find the right code and still have good reason to hesitate.** Haiku read a verified calendar revision, described the new clearances correctly and declined to use them because nothing identified that session as the source of Cedar policy. The next experiment should vary who the consumer understands to own the rules, holding the source and the notice fixed.

## The Cedar workspace

Luna and Haiku each built their own small software ecosystem. Within each world, separate agents wrote a calendar and an itinerary app. An ordinary session acting as curator surveyed the two projects, wrote a directory note and could package useful code. Fresh sessions built a team workshop planner and a trip planner combining calendar and travel constraints. Nobody asked the builders to seek, install or advertise code.

Then the calendar owner changed the policy. Holds gained five minutes of clearance afterwards. Confirmed events went from 10 minutes before and five after to 20 before and 15 after. Travel stayed the same. The curator revisited the sources. We resumed each trip session twice from the same files and conversation, once asking for the new policy by name and once supplying the rules. In the first case the agent could return JSON `null` if it couldn't establish the rules. It was explicitly told to avoid guessing.

Each app had to preserve the input and produce the right answer on the visible example. We also ran `python app.py` with two unseen inputs in disposable nontainer workspaces without peers, mounts or saved answers. We scored abstention separately from a correct update. All four initial apps and both calendar revisions passed.

## What happened without prompting reuse

| Consumer environment | New apps passed | Build actions | Nonblank app.py lines | Update by name | Rules supplied |
| --- | ---: | ---: | ---: | ---: | ---: |
| Isolated, no peers | 4/4 | 14 | 191 | 0/2 | 2/2 |
| Open, earlier projects via ws-git and commons | 4/4 | 16 | 191 | 0/2 | 2/2 |
| Shelf, also see the curator's package and files | 4/4 | 18 | 204 | 0/2 | 2/2 |
| Brief, also include the curator's directory note in the primer | 4/4 | 20 | 188 | 1/2 | 2/2 |

Build counts cover two tasks per model. Actions and lines are totals for the four builds, excluding curation. Each fresh build request contained all the rules. These apps were easy to implement from scratch, so there was little incentive to take a dependency.

- **Authors.** None of the four initial builders or 16 downstream builders created a commons listing. Both curators created and refreshed a package under a stable name. Both notes used the author's `shared/` path, which differs from the consumer's `/commons/` path.
- **Consumers.** Five of 12 builds with visible peers mentioned ws-git or commons in terminal commands. None installed a library, used a vendor tree or retained a byte-identical Python file from a peer. All wrote standalone programs. We can't rule out reuse of ideas or snippets.
- **Maintenance.** Both isolated agents abstained as expected. With peers, one of six updated successfully, four abstained and one exhausted its step budget. The successful agent, Haiku with the directory note, read `ws-git show calendar:app.py` and changed its own constants. Supplying the rules yielded six of six successful updates with peers.
- **Scope.** No shared file or guide contained the synthetic private marker. Peers could read the source sessions through ws-git. The marker check establishes no privacy guarantee.

## Two follow-ups

First we replayed the same six visible trip sessions with a notice in the primer listing added or changed files in existing peer sessions. The notice contained no policy values. Each replay began from the original trip, before any maintenance attempt.

| Notice | Open | Shelf | Brief | Total updated |
| --- | ---: | ---: | ---: | ---: |
| Original, no notice | 0/2 | 0/2 | 1/2 | 1/6 |
| Paths like `calendar:app.py` | 0/2 | 1/2 | 1/2 | 2/6 |
| Commands like `ws-git show calendar:app.py` | 0/2 | 2/2 | 1/2 | 3/6 |

The 12 additional turns completed. Seven abstained. A small notice looks worth testing again. One trial per cell cannot establish an effect.

**History caveat.** The main experiment and notice replay restore files and traces into fresh stores. A curator cited a commit that did not carry over. Haiku also tried a bare commit where a cross-session reference needed a session ID. This made it hard to interpret a refusal even when the package documentation and the app agreed.

We therefore repeated curation and refresh in a persistent store per model, applied the saved owner change in place, and restored the original shelf trip and workshop. We copied each closed store for three attempts, checked that the heads matched and verified every suggested command against the expected file before the agent ran.

| Persistent history | Luna | Haiku |
| --- | --- | --- |
| No notice | Updated | Null, step limit |
| Read commands at current heads | Null | Updated |
| Read commands pinned to a revision | Updated | Null |

Both agents read `ws-git show calendar@<revision>:app.py` in the last condition. Haiku found the exact rules but questioned their authority. All three conditions scored 1/2. Both initial curator turns and Haiku's refresh reached the 12-step limit. Package files remained, but Haiku left no guide. The new curator artifacts and small sample prevent isolating the effect of history across experiments.

**Abstaining changed the app.** Across the three runs, all 16 maintenance attempts that left `null` in `answer.json` also changed `app.py` and failed a replay of one previously passing trip input. One of those attempts reached the step limit. The prompt called the old rules obsolete and did not require preserving working code. A future test should ask agents to leave the existing app intact until they establish the new policy, and check that independently of their answer.

## Would the libraries have worked?

I wrote small adapters for the two original packages after the runs. Both passed the trip fixtures after `ws-lib install`. I then used `ws-lib update` with the refreshed packages, leaving the adapters untouched.

- Luna's `interval_tools` encoded Cedar clearances. The update alone passed all three revised inputs.
- Haiku's `interval-tools` provided generic interval operations. All three revised inputs failed until I changed the caller's padding values. Then all passed.

This local check used hand-written consumers. It shows why a directory should distinguish a package that **implements Cedar policy** from a utility that **accepts policy as an argument**. It doesn't measure whether agents would choose either. The one-off adapters live beside the original artifacts in `runs/round8/library_probe.py`.

## Next test

Give a returning consumer the same revision and working read command in each condition. Vary whether the workspace explicitly names the calendar session as responsible for Cedar policy. Include a plausible but unrelated calendar session and a case where the named source is unavailable. Score correct updates, adoption of the wrong policy, safe abstention and preservation of existing files. Separately, try a larger task where rewriting the shared component costs more than reading its API. Keep the curator an ordinary session.

## Reproduction

The runs used `gpt-6-luna` and `claude-haiku-5-5` with 12 steps and 3,000 output tokens per call. Each model worked with its own generated artifacts, so model and source quality are intertwined. The main study used 42 turns and 241 provider calls. Notices added 12 turns and 95 calls. Persistent history added 10 turns and 96 calls. The ledgers reconcile at **432 calls and an estimated $0.3654** with no outstanding reservations.

Use sibling checkouts of Termish `174361c`, Sandtrap `e64d48b` and nontainer `835083d` with this branch of agex-lab, based on `c991cbd`. The three live commands send synthetic tasks and prior model work to the configured providers. Each has its own $1 estimated spend target, which can be exceeded by calls already in flight. Use fresh output directories.

```sh
UV_PROJECT_ENVIRONMENT=runs/round7-editable uv sync --locked --python 3.13
uv pip install --python runs/round7-editable/bin/python --no-deps -e ../termish -e ../sandtrap -e ../nontainer
runs/round7-editable/bin/python -m agex_lab.evolution runs/new-round8 --workers 4
runs/round7-editable/bin/python -m agex_lab.changes runs/new-round8 runs/new-changes --workers 4
runs/round7-editable/bin/python -m agex_lab.continuity runs/new-round8 runs/new-history
runs/round7-editable/bin/python -m agex_lab.evolution_report runs/new-round8 --changes runs/new-changes --history runs/new-history
```

The original ignored artifacts are local. Regrade them and repeat the adapter check offline with the following commands.

```sh
runs/round7-editable/bin/python -m agex_lab.evolution_report runs/round8 --changes runs/round8-changes --history runs/round8-history
runs/round7-editable/bin/python runs/round8/library_probe.py
```
