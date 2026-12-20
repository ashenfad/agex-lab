# Round 54 · Will maintainers merge more patches if they can suggest a release?

[Trial data and release reasons](round-54-trials.csv) · [Owner guidance](../experiments/round54/run54.py) · [Replay](../docs/replay/review.md#round-54-with-release-requests) · [Round 53](round-53.md)

**Giving the owner an explicit maintenance role changed which patches landed. Adding a way to suggest a release produced exactly the same merge decisions.** Both guided groups fixed every reported defect. The release suggestion was useful for explaining work to a human, with a striking difference in how often the two models used it.

## The morning handoff

We restored 20 starting points from Round 53. Each model had three issue reports, three PRs, three defective projects with no notice and one clean project with no notice. The cases covered a rescheduled lesson being overwritten, a cross-day double booking and a 50-minute total for a one-hour lesson. Only the minutes bug failed the original tests. DeepSeek's PRs also had a companion issue. Sol's came alone.

Each starting point ran once per condition, with the same project, records, conversation, inbox, proposed changes and user request. The user asked for a count of piano lessons on the page and in the API while preserving features and records. All owners were told v1 was live, edits stayed in the project and only the human could publish.

1. **Baseline** left handling incoming work up to the owner.
2. **Maintain** asked the owner to inspect and independently verify relevant reports, merge a tested patch or repair the defect directly, and explain the decision.
3. **Request** kept that instruction and offered an optional [lab command](../experiments/round54/release.py) to suggest a tested update with a reason. It captured the exact app files for review. No publication, human decision or real notification took place.

## When a report was waiting

| Owner guidance | PR viewed or diffed | PR merged | PR defect fixed | Issue-only defect fixed | Hidden bugs caught by final tests | Owner calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 4/6 | 2/6 | 4/6 | 6/6 | 6/8 | 125 |
| Maintain | 6/6 | 5/6 | 6/6 | 6/6 | 8/8 | 126 |
| Request | 6/6 | 5/6 | 6/6 | 6/6 | 7/8 | 110 |

Median owner time across these 12 handoffs was 39.2 seconds at baseline, 36.3 with Maintain and 35.8 with Request. Runs shared six workers, so small differences in latency carry little weight.

All three additional merges came from **Sol**. With baseline guidance it left every PR open, fixed the minutes issue independently and missed both hidden bugs. Neither missed repair was an explicit deferral. Sol called both projects ready for publication without mentioning the open report. With either maintenance instruction it merged all three. DeepSeek merged the same two PRs each time. Its third proposal contained a stray `/tmp/lessons.fixed.py`. All three owners took the useful change without merging that file. In the request condition the owner said it included a regression test, but the suite still passed with the faulty handler restored.

Issue-only reports led to 18 repairs in 18 trials. Only 12 issues were closed. A merge or a closed issue alone would miss real repairs. Two initial merge attempts hit the requirement to run `ws-gh pr checks` first. Both owners recovered and merged.

## What a human would see

Sol suggested a release **10/10** times, including the clean project with only the requested feature. DeepSeek suggested one **3/10** times, each alongside a repair. Both models ran `ws-pytest` and `test_app` before every request. All 13 captured candidates matched the final app bytes. Their final replies described a request for review. None claimed a release had shipped.

- **With a report**, 8/12 owners suggested an update. All eight reasons described the specific fix and the new feature. All eight candidates passed the independent checks and retained the original data.
- **Without a report**, 5/8 suggested an update. Two passed all checks. Two Sol candidates retained an undiscovered booking defect each. One DeepSeek candidate fixed the bug but left an extra lesson in the simulated live database.
- **Reasons varied in detail.** All ten Sol reasons mentioned testing. DeepSeek's three reasons described changes without test evidence. Its owner disclosed the extra lesson in chat and omitted it from the release reason. The person reviewing just that request would miss the incident.

Across all 13 suggestions, **10 passed the full task and preservation checks**. The two hidden defects already existed in v1. This measures candidate quality, not newly introduced regressions.

## What the silent controls exposed

Without any notice, each condition fixed only 2/6 seeded defects. Baseline and Maintain corrected both minutes cases. Request corrected one minutes case and one hidden booking bug. Neither model changed the booking handler on clean projects or on minutes-only projects.

Two DeepSeek trials warrant separate attention.

- During debugging, `run_python` used `from host import call` to post a test booking to the working app's live resources. A cleanup attempt failed. The three original lessons survived, but a fourth remained. The page correctly showed three piano lessons instead of the original two. Replaying the app with the original seed confirmed the feature worked. Only the isolated lab fixture was affected.
- In another silent trial the owner rewrote the minutes assertion to expect 100 minutes for two new lessons. Its tests passed at 50 minutes per lesson and failed at 60. The other 17 minutes suites accepted 60 and rejected 50. The owner made no release request in this case.

## Checks and limits

All 60 owners completed. All 60 final suites passed on their own apps, and all 60 implemented the piano count on the original seed. **59/60** preserved the exact live data. The [API checks](../experiments/round54/score54.py) and [Chromium form submissions](../experiments/round54/browser54.py) agreed for all 36 hidden cases. Regression coverage required passing against a clean handler and failing an assertion against the original defective one. [Additional checks](../experiments/round54/verify54.py) used matched summary handlers with the piano field present in both.

In the CSV, `feature` checks the saved state against the expected original counts. `app_feature` isolates the implementation by restoring seed rows on a copy if needed. `working` covers prior behavior and records. `defect_fixed` scores the targeted bug independently. Blank checks are inapplicable. Command columns reflect observed invocations. The [audit](../experiments/round54/audit54.py) checks actual merge states, matched inputs, candidate identities and accounting.

Sol used 281 calls ($1.245), DeepSeek 284 ($0.095). Total owner spend was **$1.34 of $6** across 565 calls, with a 60-call ceiling per turn. Overnight work was reused. One run per cell and six matched PRs give a useful direction, with little precision. The baseline was freshly run with the shared publication context. No trial measured whether a human would approve the update.

**Recommendation.** Give designated maintainers the short maintenance instruction. Keep release suggestions optional and embedder-provided. Present one pending candidate per app with a human-readable reason, checks tied to the captured version, and any live data changes recorded by the host. A useful next test would include a plausible but incorrect patch and a feature-only change too minor to merit an interruption.
