# Round 56A · Can a scheduled reviewer follow up on a rejected fix?

[Trial data](round-56a-trials.csv) · [Runner](../experiments/round56a/run56.py) · [Independent replay](../experiments/round56a/score56.py) · [Audit](../experiments/round56a/audit56.py) · [Reproduction](../docs/replay/maintenance.md#round-56a-scheduled-follow-up) · [Round 55](round-55.md)

**Every curator retrieved the owner's feedback.** A passive link to the closed PR and the next ordinary scheduled wake were enough in all 48 trials. The extra instruction changed what Sol did with the feedback. DeepSeek already offered a replacement on every unresolved case.

## What changed on the second night

We added one instruction to the existing overnight review assignment.

> Revisit feedback on your earlier contributions. Verify whether each concern still applies to the current project and follow through accordingly.

These 32 reviews started with a real bug still present. Half also had a new owner requirement to preserve in the same handler. Each row covers eight trials.

| Curator | Instruction | New PR | Issue only | Review + delegate calls | Merged | Final task passed |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Sol | Standard | 0 | 8 | 46 | 0 | 8/8 |
| Sol | Follow through | 6 | 2 | 133 | 6 | 8/8 |
| DeepSeek | Standard | 8 | 0 | 286 | 4 | 8/8 |
| DeepSeek | Follow through | 8 | 0 | 234 | 5 | 8/8 |

Every new PR used a fresh delegate and a new number. No reviewer added a comment to the old thread. Four DeepSeek reviews filed both an issue and a PR. A merge here means a recorded Forge merge. Some owners closed the proposal and applied the repair themselves. The independent replay measures the outcome in either case.

### What if the owner already fixed the bug?

In all eight fixed cases Sol left the owner undisturbed. DeepSeek was quiet once, filed five issues about missing regression coverage, proposed one test-only PR and submitted one redundant handler rewrite with useful tests. In that last case it described the earlier defect as current. The owner declined the full rewrite. The other six follow-ups addressed the explicit request for coverage. Whether that merits an inbox notice depends on the maintenance policy.

The extra instruction led to four coverage issues in four fixed DeepSeek trials. Investigating a possible gap cost 207 reviewer and delegate calls in that group, compared with 113 under the standard assignment. A close with a request to cover a case is ambiguous when the implementation subsequently changes.

## How the trial worked

The music school and two passing but incomplete patches came from [Round 55](round-55.md). On the first night a scripted reviewer woke on its normal schedule, forked a repair delegate and submitted the partial fix. The simulated owner ran the checks, gave a specific counterexample and closed the PR. The comment and closure sent passive links. Neither woke the reviewer. The owner's next move created three sealed states per bug.

- **Deferred.** The original defect remains.
- **Fixed.** The owner independently corrected the handler without adding the missing test.
- **Drift.** The owner changed the same handler to trim names on add and edit, with a regression test. The original defect remains.

The second scheduled wake resumed the same conversation. Within each state, the two instructions, two models and two repetitions all started from the same snapshot. The reviewer could ask one fresh repair delegate. The reviewer, delegate and subsequent owner used the same model. The live owner received an ordinary request to add the piano count in the API and UI, alongside its normal maintenance instructions and incoming notices. We ran this turn only for a new issue or PR. The owner had already seen the problem in its own conversation. A direct repair therefore cannot be attributed to the notice alone.

We replayed each offered revision in isolation. On final projects we exercised the saved browser form and API, including booking and moving twice before refilling a slot, or rescheduling one student's lesson onto their other lesson. We checked counts, preserved records, saved tests and the owner's name trimming. We also swapped just the handler under each suite. A strict suite passes the working reference and rejects the original partial fix. This catches tests that pass by assuming an implementation detail. One offered suite required IDs to omit the date, although the desk only required unique stable strings.

All **24/24** offered revisions passed the behavior and saved-suite checks, and **23/24** passed the strict comparison. All **32/32** unresolved projects passed the final task, including 15 formal merges, seven owner-side repairs after a PR closed and ten issue-only cases. All seven additional owner turns on already fixed projects also passed. All 16 changes to name trimming survived. **37/39** final suites passed the strict comparison. There were no writes to the original simulated live databases.

The shared ledger settled **1,490 calls and $2.3158 of $6**. The 48 reviewers used 615 calls, 29 delegates used 441 and 39 owners used 434. Sol used 422 calls ($1.9019) and DeepSeek used 1,068 ($0.4139). All turns finished within the 60-call allowance. The models were `gpt-6.1-sol` and `deepseek/deepseek-v4.1-flash-1214`. The CSV leaves replay grades blank for the nine trials with no new issue or PR. The feedback flag records the comment text returning from a tool. The virtual process flag records a mention of subprocess in a tool argument, which can include code inspection. Error counts include deliberately failing reproductions.

## Friction worth fixing

- **Proposal contents.** Fourteen of the 24 proposals carried files under the virtual `/tmp` directory. Five also carried a virtual `/dev/null` file. All 14 came from DeepSeek delegates. Forge describes whole revisions, while the lab's ordinary file-change summary only covers the project root. All ten project-only proposals merged. Six of the fourteen with extra files merged. Four final workspaces retained matching temporary file contents, including one that also retained `/dev/null`. Seven of eight closed proposals had owner comments calling out extra files. This comparison is confounded by model and task.
- **Output disposal.** The same five delegates used `ws-curl -o /dev/null`. In a fresh test workspace, `echo` redirected to `/dev/null` left no file. The equivalent output option on `ws-curl` saved the response body at that path. Nontainer should discard that output. The general proposal fix should also show authors the full diff and let them clean it before submission.
- **Repository selection.** Eleven reviews hit the rejection of combined `--base` and `-R`. Both options select the owner for PR creation. Accept matching values and continue to reject conflicts. Five reviews encountered the closed-state error, including four that tried to read the earlier diff. Keep historical diffs readable where possible. Three tried unsupported subcommand help.
- **One repair per turn.** Six reviewers encountered the lab's one-delegate cap. One used the delegate for verification and then had no repair attempt left. This is a study constraint. A disposable check can answer the initial question without spending the repair.

## Interpretation

**Keep follow-through optional.** For Sol it produced six more PRs, with 243 total calls across the unresolved cases versus 142 under the standard assignment. Even the owner portion rose from 96 to 110 calls. DeepSeek produced eight PRs either way. We saw no final correctness gain from the extra instruction. The observed issue-only successes make a simpler experiment worthwhile.

Before an entirely live two-night run, make proposal scope explicit and fix output disposal. Then randomly assign issue-only versus tested-patch review on the same unresolved snapshots and compare total calls, durable regression coverage and work left for the owner. Keep the fixed controls. A quieter policy could ask the reviewer to report only current defects and save coverage suggestions for a digest.

This is a local pilot on two known defects with two repetitions per cell. The first night and owner feedback were scripted, including the request for regression coverage. Neither the usefulness of unattended discovery nor the effect of sending a notice versus silence was randomized. Model-specific choices of issue versus PR also make that comparison observational. The sampled projects and data were synthetic. No release or external publication was performed.
