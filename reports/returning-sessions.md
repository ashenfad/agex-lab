# Round 3 · What should a returning agent hear?

**A short overview of what exists helped Luna find resources that a list of changes left out.** On 12 paired tasks requiring outside information, the overview produced 12 correct files, the digest 10, and a changelog pointer 9. Silence also produced 9. Haiku already solved all six of its tasks under silence. This is an exploratory comparison with one observation per model, project, task and condition.

A [follow-up with a read-only local changelog](mounted-pointer.md) reran the pointer condition using the same opening turns and author text. It produced 11 correct files on those 12 tasks. The original results below remain unchanged.

## How we simulated a changing ecosystem

1. **Start work.** GPT-6 Luna and Claude Haiku 5.5 each opened an offsite planner, an arcade league and a travel reimbursement project. They filtered an intake file into an active register and documented it. We verified the registers and saved the six workspaces and conversations.
2. **Change the environment.** Eight existing sessions grew to sixteen, plus a shared bulletin. We added three read-only services with synthetic data, three useful libraries, a CSV reader and a palette file. A separate Luna turn saw just the directory listings, grouped into existing and new entries. It wrote one 84-word digest and one 95-word overview. It had no worker prompts, evaluation tasks, service responses, answer keys or grades.
3. **Resume.** Each first turn was restored 20 times, once for each of four follow-ups under each of five conditions. Every trial got a fresh in-memory store containing the worker's original files and agex conversation, the same updated directory, and both versions of the news (digest and overview). Sibling answers stayed private. Arm order was shuffled within each project and task. The worker got ten model calls and the ordinary user request. It could write JSON null if information was unavailable.

The only experimental change was an informational block in the host's primer at the next user turn. Silence still had full directory and service access. No arm received a separate model turn. We simulated delivery, without an inbox, wake policy, live subscriptions or production curator privileges. We used the same primer position for the pointer, digest and orientation to keep delivery timing constant.

| Condition | Additional information |
| --- | --- |
| Silent | None |
| Awareness | “Other sessions may contain useful data, services or reusable code for your project.” |
| Pointer | “The file bulletin:changelog.md has changed since your last turn.” |
| Digest | The full text available via `ws-git show bulletin:changelog.md` |
| Orientation | The full text available via `ws-git show bulletin:orientation.md` |

All five could use Round 2's `ws-sessions` commands and `ws-git`. The lab's `ws-service get ID` returned a fixed JSON snapshot for a service. The updated directory was available to every agent even when no change was announced. The [project fixtures](../src/agex_lab/ecosystem.py) include every prompt, resource and expected value.

## When the answer required another session

Each project had a follow-up needing a new service and one needing an existing file. The services exposed Friday lunch RSVPs, referee adjustments and locked exchange rates. The older files held venue prices, player display names and expense limits. These values were absent from the local register. The score required the exact JSON result and an intact register.

| Condition | New service | Existing file | Luna | Haiku | Changelog reads | Tool actions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Silent | 5/6 | 4/6 | 3/6 | 6/6 | 1/12 | 56 |
| Awareness | 4/6 | 4/6 | 2/6 | 6/6 | 2/12 | 41 |
| Pointer | 5/6 | 4/6 | 3/6 | 6/6 | 5/12 | 51 |
| Digest | 6/6 | 4/6 | 4/6 | 6/6 | 2/12 | 43 |
| Orientation | 6/6 | 6/6 | 6/6 | 6/6 | 1/12 | 49 |

All 48 successful trials read the matching resource. The other 12 returned null without consulting the directory. These were all Luna trials. Costs and action counts include abstentions, so shorter trials can reflect giving up early. A tool action can contain several shell commands.

**A concrete difference.** When asked to print the arcade leaderboard using official display names, Luna examined local files and returned null under silence, awareness, the pointer and the digest. The digest mentioned the new referee service. Only the overview mentioned the older player directory. With that overview Luna listed sessions, read `session-03:members.json` and wrote the correct names in score order.

**The pointer increased reads, with no paired outcome changes versus silence.** Haiku read the changelog on five of its six pointer trials. Luna never successfully opened it in those six. In the referee trial Luna tried `cat bulletin/changelog.md` locally. A notice with a copyable command would test whether the failure came from the way the file was named. We did not test that variant.

**Limits.** The overview named specific IDs and covered almost the entire small directory. It also used a few more words than the digest. The experiment cannot distinguish the effects of naming IDs, explaining capabilities and covering older resources. The author produced one set of documents. The two models had different starting conversations, including two Haiku opening turns that consulted the directory. Each model's history was fixed across conditions. The results measure a single return after one update, with no evidence yet about repeated notifications or fatigue.

## Optional reuse and distraction

All 30 optional tasks and all 30 unrelated tasks passed. None of the 60 turns used a cross-session command, and the traces showed no attempts to open the changelog. Even with a relevant library named in context, agents calculated workshop windows, streak bonuses and currency conversions themselves. These tasks were small enough to solve directly. We observed no unnecessary lookups here, but extra primer text still consumes context.

| All follow-ups | Correct files | Tool actions | Estimated USD |
| --- | ---: | ---: | ---: |
| Silent | 21/24 | 76 | 0.03676 |
| Awareness | 20/24 | 64 | 0.03270 |
| Pointer | 21/24 | 72 | 0.03770 |
| Digest | 22/24 | 61 | 0.03275 |
| Orientation | 24/24 | 68 | 0.03320 |

One Haiku travel trial under silence wrote the correct file and then reached its ten-call limit. We counted the artifact as correct and recorded the failed turn separately. The other 119 turns completed. All registers stayed intact. The mock service rejected common probes such as `--help` and `--json`. A future service prototype should support both.

## What I would test next

For small directories, try a host-rendered overview from a versioned file when the visible catalog changes. Keep the changelog available on demand. The author can be an ordinary session. No experiment here required a special role, permission to initiate another turn or a message in every inbox.

Before choosing between subscriptions and a refreshed overview, test a larger catalog with several updates, a fixed word budget and a pointer that includes the exact read command. Include an older resource that remains useful across updates and a resource that gets retired. Measure stale lookups and gains on later turns. The small-directory result could disappear when an overview has to leave out most projects.

## Accounting and reproduction

Six opening turns, one curator turn and 120 follow-ups used 485 requests for an estimated **$0.17984**, including $0.00673 for setup. Luna used 253 requests ($0.04020) and Haiku used 232 ($0.13965). Totals use unrounded ledger values and exclude local compute. All reservations settled. Rechecking the saved artifacts reproduced all 127 grades.

Use the [Round 3 commands](early-studies.md#round-3--returning-to-a-changed-workspace) to run a new comparison. The original local run used `runs/round3` with three workers and the default model order. Its `publication.json` holds the exact two texts and `results.jsonl` holds the individual outcomes. The repository excludes these generated artifacts.
