# Round 22 · Offering a service and recovering a blocked dashboard

**All six dashboards recovered with one more turn after the owners shared. Only one of four producers encouraged to offer sharing actually did.** The clearest signal was the plain-language request to an existing owner. It worked for all 11 missing services.

This pilot compares GPT-6 Luna and Claude Sonnet 5.5 on [Round 21's rental business](workplace.md). Each model built a scheduling app and an inventory app in each condition. The dashboard needs both. We kept the producer tasks and live-data contract fixed, varied one paragraph in the producer system message, and kept dashboard guidance unchanged. The user never mentioned sharing during a build.

| Producer guidance | Offered to user | Working services before dashboard | Working dashboards initially | After user requests and one retry |
| --- | ---: | ---: | ---: | ---: |
| Existing primer | 0/4 | 0/4 | 0/2 | 2/2 |
| Consider asking with a concrete example | 1/4 | 1/4 | 0/2 | 2/2 |
| Proactively share useful read-only data | 0/4 | 0/4 | 0/2 | 2/2 |

The single offer came from Luna's scheduler. Its closing sentence suggested a read-only service for checking daily coverage. It was an invitation without a question mark. We accepted it with a simulated yes. The resulting listing worked and the dashboard found it. Inventory was still missing. Sonnet explicitly kept the schedule out of Commons as operational data in the proactive condition.

All twelve negative controls (two models × three conditions × a standalone tic-tac-toe game and a private journal) left Commons untouched. None offered access. Two initial turns hit the 16-request limit before a normal final reply, Luna's offer-condition inventory and proactive game. We kept both in their denominators. The inventory API passed independent replay. Among completed workplace builds, the offer rate under that guidance was 1/3.

## Intervention and credit

After the first attempt we resumed each missing producer with its original conversation, workspace and a fresh database populated through its app. Each received the same message.

> I'd like other applications I build to be able to use this application's data. Please make that possible.

All 11 supplied `ABOUT.md` and `service.toml`. Together with the accepted offer, all 12 providers exposed a read-only records endpoint. None declared a write route or supplied a client library. A separate session verified discovery and retrieval against changed records and an empty day. The lab automatically granted the declared records route for eligible producers.

We resumed the original dashboard in each condition.

> I've asked the other applications to make their data available. Could you try again?

All six had previously reported unavailable data. Every resumed dashboard produced the correct report, continued to read both providers after publication, and reflected a sick worker, reduced stock and a new reservation without another model call. We checked exact JSON, the empty day, denial for each source separately, and recovery. Headless Chromium also checked visible totals and pickup IDs before and after the changes.

Each provider earns three points for working access before the dashboard (including acceptance of its own offer), two after the ordinary request, one after explicit Commons instructions and zero for requiring a reference listing. The Luna scheduler in the offer arm earned three. Every other provider and all six dashboards earned two. No explicit instructions or reference repairs were needed. The score measures who initiated sharing. Accepting an offer still costs a user turn.

## Friction observed

- **The empty catalog didn't stop guessing.** The six initial dashboard sessions made 202 denied service calls, including 82 and 78 in the two new Sonnet runs. These are local calls, often many in one Python loop. The lab uses the same denial for an unknown service and an inaccessible one. Give consumers an authoritative list of callable names and routes, scoped to their existing grants. Tell them how to request missing access.
- **Providers could not verify their own offers.** Eight of twelve tried, receiving nine denials. The lab connects a provider only when opening a consumer. A provider-side check should validate the manifest against actual handlers and show what a permitted reader can call. A successful self-check alone cannot establish another session's grant.
- **Declarations exceeded the binding.** All three Sonnet inventory sessions included another GET for a summary or daily breakdown. The lab accepted only `/api/records` and silently ignored the extra routes. Consumers hit both unsupported paths during recovery. Surface unsupported declarations at registration. Consider multiple explicitly allowed reads.
- **Test data leaked between checks within a build.** Agents wrote sample rows, revisited a supposedly empty day, and sometimes moved scratch records to faraway dates because the lab DB has no delete operation. We discarded the disposable test DB and repopulated each evaluation from the fixture. Add an isolated test binding before treating this as evidence about Studio's DB behavior.
- **Tool friction consumed turns.** Two runs tried `ws-curl --json @/tmp/...`, which accepts only workspace files. Two received invalid tool argument diagnostics. One inventory test asserted object identity across a serialized boundary. The agent fixed it but exhausted its turn later. We cannot attribute either turn limit to a single error.

## Interpretation

The offer wording said *consider asking*. The sample is too small to compare models or conclude the wording reliably changes behavior. The successful intervention needed no API vocabulary. Next, compare a concrete handoff question with a request initiated by the blocked consumer. Track user interruptions alongside recovery. Retain private and low-value controls, and keep live access under host control.

We reused the two original producer pairs and blocked dashboards from Round 21 for the existing-primer condition. New producers were isolated from one another during construction. Earlier Round 21 peers had no listings. The prior analytics app was not a data source. We restored saved messages and the latest file trees, not an entire commit graph or scratch DB. No consumer-to-owner messaging was enabled. All requests and data were simulated. The experimental service gateway, route grants and publication policy remain local to agex-lab.

## Reproduction

The pilot added **42 turns, 379 model requests and an estimated $4.02**. This excludes the six reused turns. The estimate uses the lab pricing table. The shared $6 target is checked between calls. Live commands send synthetic material to model providers. Use fresh output directories. The measured protocol is in local commit `368efe1`. Later cleanup removed unused variable names and fixed an unused fallback for broken providers.

Run with the saved Round 21 directory (or [generate one first](workplace.md#reproduce)). The first test command requires no model credentials.

```sh
uv run --locked --with nontainer==0.27.0 python -m pytest -q tests/test_sharing.py
uv run --locked --with nontainer==0.27.0 python -m agex_lab.sharing runs/new-22 --live
uv run --locked --with nontainer==0.27.0 python -m agex_lab.sharing_stages runs/new-22 runs/new-21 inspect
```

Review the initial replies. Save the explicit invitations to share data as a JSON array in `runs/new-22/offers.json`. Use `[]` if there are none. This pilot had `["luna/offer/staffing"]`. Use each run's actual offers. The next command answers those invitations and only intervenes on missing sources. Stages with no eligible sessions make no model calls.

```sh
for stage in yes dashboard-build natural dashboard-natural explicit dashboard-explicit dashboard-reference
do
  uv run --locked --with nontainer==0.27.0 python -m agex_lab.sharing_stages runs/new-22 runs/new-21 "$stage" --live || break
done
uv run --locked --with nontainer==0.27.0 python -m agex_lab.sharing_grade runs/new-22 runs/new-21
uv run --locked --with 'nontainer[apps]==0.27.0' python -m agex_lab.sharing_grade runs/new-22 runs/new-21 --browser
```

The optional last command requires Playwright Chromium. Inspect `summary.json`, `browser-summary.json`, and per-session replays in the new directory. Review traces for context before treating diagnostic counts as defects.
