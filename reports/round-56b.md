# Round 56B · Should a reviewer send an issue or a tested patch?

[Trial data](round-56b-trials.csv) · [Runner](../experiments/round56b/run56b.py) · [Independent replay](../experiments/round56b/score56b.py) · [Audit](../experiments/round56b/audit56b.py) · [Reproduction](../docs/replay/maintenance.md#round-56b-paired-issue-and-patch-assignments) · [Round 56A](round-56a.md)

**A tested patch helped DeepSeek preserve the counterexample.** Sol handled every issue successfully on its own. Counting the reviewer, delegate and owner, the patch assignment cost about twice as much and saved no owner work overall. I'd make the choice a recipe setting, use issues for routine findings and prioritize patches for defects that can lose data or have survived an earlier fix.

## When the bug was still present

Each model saw eight matched pairs. Counts are totals by assigned instruction, including one fallback and one instruction violation. The owner was an agent. Calls are model requests, a proxy for effort.

| Model | Assignment | Issues | PRs merged / filed | Owner calls | All calls | USD | Complete | Durable tests |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sol | Issue | 8 | 0 / 0 | 77 | 126 | 0.590 | 8/8 | 8/8 |
| Sol | Patch | 0 | 8 / 8 | 98 | 251 | 1.216 | 8/8 | 7/8 |
| DeepSeek | Issue | 7 | 1 / 1 | 93 | 192 | 0.055 | 6/8 | 4/8 |
| DeepSeek | Patch | 1 | 7 / 7 | 88 | 316 | 0.109 | 8/8 | 8/8 |
| Both | Issue | 15 | 1 / 1 | 170 | 318 | 0.645 | 14/16 | 12/16 |
| Both | Patch | 1 | 15 / 15 | 186 | 567 | 1.325 | 16/16 | 15/16 |

- Patches took more calls in 15 of 16 pairs, with a median increase of 14. Owners used fewer calls in six pairs and more in ten. The owners alone cost $0.439 under the issue assignment and $0.588 under the patch assignment.
- Both assignments completed 14 pairs successfully. Patches alone completed the other two. Four pairs gained durable tests with a patch and one lost them. Both assignments kept the new name-trimming behavior in all eight drift cases apiece.
- One DeepSeek issue reviewer ignored the instruction against delegation and submitted a PR. One DeepSeek patch reviewer fell back to an issue after spotting an unsupported instrument in a delegate's test and exhausting the single repair allowance. Both owners succeeded. Excluding both pairs leaves 14 matched pairs. Issues used 261 calls, completed 12 tasks and left 11 durable suites. Patches used 469 calls, completed 14 tasks and left 13 durable suites. Every remaining patch assignment took more calls. This subset selects on agent behavior.

## What changed in the saved projects

All 32 owners delivered the piano counter. All 16 submitted PRs passed the independent behavioral replay, passed the reference comparison, caught the first rejected fix and merged. Owners closed 12 of the 16 issues. The final outcome depended on what the owner did next.

- **Missed notice.** One DeepSeek owner received the issue link and title, did the piano work and never opened the issue. Reusing the slot still lost a lesson through both the API and the browser.
- **Test isolation.** Another DeepSeek owner fixed the collision but wrote three extra rows directly to the simulated live database from Python. The original records survived. Its saved test also randomized a date while retaining a literal date assertion. We scored both failures, even though the handler worked on a clean seed.
- **Loss of detail.** Both DeepSeek issue reports on the unchanged scheduling conflict described two lessons for the same student. Both owners fixed the handler but tested two different students. Those tests caught the original bug and passed the incomplete first repair, which exempted all lessons for the same student.
- **Overspecified test.** One Sol owner added a test requiring a particular ID ending in `/2`. It caught both broken versions but rejected an equally valid reference implementation. The PR's own suite had passed the comparison.

## The quiet controls

All 16 reviewers stayed silent when the owner had already fixed the bug without adding coverage. No delegates ran and no new notices appeared. All 16 subsequent owners completed the feature. None added a suite that caught both regressions. Quiet reviews still took 152 calls. Including 138 owner calls, these trials cost $0.458. The explicit instruction to stay quiet and the missing tests are both relevant when choosing a policy. Round 56A used a different instruction and skipped silent owner turns.

## Friction and the local Nontainer fixes

The project boundary worked. The scorer compared each frozen proposal with its source revision and found **11 temporary files excluded across four PRs**. Every offered file matched its source. Two delegates used `ws-curl -o /dev/null`. Neither left that file in the recorded changes. No reviewer hit the earlier matching-repository or help errors. One reviewer tried to run checks on a closed PR and received `Already closed`. Reading the historical diff worked.

**The bigger gap is independent verification before merge.** All eight Sol owners with a PR tried to run the delegate revision through `ws-env run --from` and got `Project unavailable`. The [lab owner profile](../src/agex_lab/worlds/rental/world.py) grants disposable execution on the owner's own project. The [reviewer profile](../src/agex_lab/worlds/rental/review.py) can also run its delegate's exact answer. A frozen Forge tag is available to inspect through a worktree, while the ordinary runner expects a session revision.

In six of those eight trials a single shell submission attempted an extra probe, posted a success comment and merged even though the probe failed. The configured PR checks really had passed. All six owners attempted to correct the timing of their independent verification afterward. Forge rejected the comments because the PR was closed. The final code passed independent replay, but the recorded review overstated the evidence available at merge time.

I'd try a command such as `ws-gh pr run 2 -- python -` against the same disposable candidate as configured checks. That would let the owner supply a counterexample without access to the delegate workspace. Teach owners to inspect its result before commenting or merging, and allow follow-up comments on closed work. An issue-only instruction also needs an actual capability restriction if an embedder requires strict enforcement.

## Method and limits

We copied the six sealed music-school states from Round 56A. A scripted first-night reviewer proposed an incomplete fix. The owner gave a concrete counterexample and closed it. The defects were loss of a booking on repeated reuse of a vacated slot and a double booking on a move to a different day. For each defect the owner had deferred the fix, independently fixed it, or changed the same handler to trim names while leaving the bug intact.

On the second scheduled wake the reviewer received its passive links. All 48 retrieved the original feedback. Both instructions required a reproducible current defect, expected and observed results, and silence for correct behavior even if tests were missing. One asked for a single issue without delegation. The other asked for one inspected, tested PR from a fresh delegate and allowed an issue fallback. We kept the same tools in both groups. Every owner then received the same unrelated API and UI request and any passive notice. No extra wake was needed.

We shuffled pair order and assignment order within each repetition using seed 5602. Each pair shared a snapshot, histories, model and repetition. The audit checked the prompts, deliveries, snapshot hashes, model identities and settled ledger. The reviewer, delegate and owner used the same model within a trial. There were two repetitions per cell and no control that withheld notices on unresolved work. Owners already knew the first counterexample. This measures follow-up on two known defects. It cannot establish whether a reviewer discovers new defects or whether an issue beats silence.

**Complete** requires correct API and browser behavior, saved tests, the requested feature, preservation of the owner's edits and unchanged simulated live data. Replays use disposable copies with the original data restored for functional checks. **Durable** requires the saved suite to pass on the final handler and a working reference, then fail on both the original defect and the rejected partial repair. Only the handler changes during these comparisons. The CSV counts tool errors including intentional reproductions. The reviewer friction flag includes closed checks. Owner errors can appear inside otherwise successful shell commands, so the separate owner flags inspect the full tool output.

The ledger settled **1,175 calls and $2.4283 of $6** across 48 reviewers (487 calls), 17 delegates (194) and 48 owners (494). All turns finished within the 60-call allowance. Sol (`gpt-6.1-sol`) used 485 calls and $2.1907. DeepSeek (`deepseek/deepseek-v4.1-flash-1214`) used 690 and $0.2376. Projects and records were synthetic. The branches, raw traces and reports stayed local.
