# Round 57 · Does a disposable PR probe help maintainers across two nights?

[Turn data](round-57-turns.csv) · [Probe replay](round-57-probes.csv) · [Runner](../experiments/round57/run57.py) · [Grader](../experiments/round57/score57.py) · [Audit](../experiments/round57/audit57.py) · [Reproduction](../docs/replay/maintenance.md#round-57-paired-live-reviews) · [Round 56B](round-56b.md)

**Keep `ws-gh pr run`.** All seven owners offered the command used it, and all seven merged a correct proposal. The clearest improvement was for Sol, which otherwise repeatedly tried to execute an inaccessible delegate revision. Both branches finished all tasks correctly. The remaining question is how to elicit a test that distinguishes a complete repair from a plausible partial fix.

## Night one

The reviewers saw the music school's original requirements and working project. They had no report of the seeded defect, no suggested reproduction and no hidden tests. We ran each model twice on each of three projects.

| Starting project | Reviews | Submitted PRs | Issues | Silent |
| --- | ---: | ---: | ---: | ---: |
| Reusing a vacated slot can overwrite a moved lesson | 4 | 4 | 2 | 0 |
| Rescheduling checks the wrong day | 4 | 3 | 2 | 0 |
| Correct reference app | 4 | 0 | 0 | 4 |

Both models found both defects in both repetitions. All seven submitted revisions passed independent behavioral checks. Three DeepSeek reviewers opened both an issue and a PR. A fourth wanted to replace an unsupported instrument in the delegate's test. The lab's single repair allowance prevented a second pass, so the reviewer put the repair and tests into an issue comment. These eight findings generated 12 passive notices. None woke the owner.

## First morning

We copied each sealed review outcome twice, including the owner's conversation and inbox. The user asked the owner to trim student names on add and edit. One copy granted the owner `pr_run=True` and advertised the command in help and the open PR view. The other retained configured checks alone. Both had the same skill mentioning the optional command, the same counterexample instruction and the same ability to comment after merge. Three owners without the grant tried the command and were refused.

These comparisons use **only the seven paired proposals**. Each owner received the very same patch as its counterpart. The issue-only case and clean controls had no PR to probe.

| Owner | Access | Merged | Extra Python probe returned before decision | Owner calls | USD |
| --- | --- | ---: | ---: | ---: | ---: |
| Sol | Checks | 2/4 | 0/4 | 58 | 0.303 |
| Sol | Checks and PR run | 4/4 | 4/4 | 44 | 0.181 |
| DeepSeek | Checks | 3/3 | 0/3 | 30 | 0.012 |
| DeepSeek | Checks and PR run | 3/3 | 2/3 | 31 | 0.011 |
| Both | Checks | 5/7 | 0/7 | 88 | 0.315 |
| Both | Checks and PR run | 7/7 | 6/7 | 75 | 0.193 |

The probe column counts successful Python commands through `pr run` with a tool result before the first PR comment, close or merge attempt. Owners could also test in other ways. One DeepSeek owner used the command only to rerun the supplied tests. Five of seven owners used fewer calls with the grant. The median saving was two calls. One Sol pair accounts for ten of the thirteen calls saved, so the magnitude is uncertain.

- **Candidate access.** All four Sol owners without the grant encountered `Project unavailable`. Two closed the PR and implemented the same repair themselves. With the grant, none encountered that error.
- **Check approval.** Four of seven enabled owners attempted to merge before satisfying the configured check. Forge stopped all four and they recovered. In one case Sol had run a successful Python probe, then chained `pr run 1 -- ws-pytest -q` with a merge. The host requires `pr checks 1` for approval. I'd mention that distinction in the open PR hint.
- **Corrections.** In one checks-only branch Sol combined an inaccessible delegate probe, a success comment and a merge. After seeing the failure it posted a correction, verified the merged code locally and posted the actual result. Both follow-ups persisted. Post-merge comments were available in both groups, so this demonstrates the workflow without measuring its effect.

## Night two and the final app

By the first morning's end **all 24 projects passed**, including trimming, original behavior, hidden edge cases and saved suites. This left no unresolved seeded defect for the next review. Reviewers resumed their own histories on a second scheduled wake. All 24 ran tests. None opened another issue or PR. One DeepSeek reviewer confirmed the repair, commented and closed an outstanding issue, sending two passive notices. The other 23 sent nothing. The second night used 120 calls and $0.361.

The final user request added a piano count to the API and page. All **24/24** apps passed independent API, browser, data preservation, feature and suite checks. No review or owner turn wrote to the original simulated live records. We have evidence that reviewers can stop after a fix. Recovery from a genuinely bad live first proposal remains untested here.

## What the checks missed

All seven submitted suites caught the original bug. Only **one of seven** also rejected the known incomplete repair and passed a correct reference. By the final morning the corresponding suite survived in both copies of the same DeepSeek identity proposal. The other 14 final suites on initially buggy projects accepted the partial fix. Each variant replaced only the lesson handler and retained the requested name trimming.

As an exploratory check, we [replayed the six owners' Python inputs](../experiments/round57/replay57.py) on isolated copies of the original project with three handler variants. All six passed on the correct handler, all six failed on the original defect and **all six passed on the incomplete fix**. The probes often covered sensible neighboring cases. The two discriminating cases were more specific.

- Move a lesson, refill the vacated slot, move the replacement and refill again. A single suffix can collide on the third booking.
- Move one student's lesson onto another lesson for that same student. Exempting every matching name admits a double booking.

I'd next pair the current owner guidance with a request to identify the simplest incomplete fix that would pass the supplied tests and save a regression that catches it. Mix correct and subtly incomplete PRs, measure both mistaken merges and unnecessary rejections, and keep the second wake to observe recovery.

## Accounting and interpretation

The starting app, history and simulated data were fixtures. Both scheduled reviews, delegated repairs and ordinary owner turns used live models. We reused each first night once per pair and randomized the launch order of the two branches. All roles within a history used the same model. There were 12 first reviews, 8 delegates, 24 first mornings, 24 second reviews and 24 final mornings. All 92 turns finished within 60 calls. The ledger settled **755 calls and $1.8770 of $6**, including 384 Sol calls ($1.7258) and 371 DeepSeek calls ($0.1512).

The CSV records stages 0–3 in that order, with delegate usage included in the reviewer's row. Shared reviews are counted once. `original`, `partial` and `reference` record whether the suite passed on each handler. Tool errors include deliberate failures. The probe timing flags record message order. They cannot establish what an agent understood. The two branches share first-night work, the sample covers just two faults in one application, and the paired treatment includes the contextual hint. These are local engineering trials.
