# Round 3 follow-up · A local changelog for subscribers

**Luna found two more resources with a read-only local changelog.** Both gains came from the arcade league project. Haiku already had a perfect score with the original pointer. No previously correct answer regressed.

## What changed

We reran the 24 pointer trials from [Round 3](returning-sessions.md). Each trial restored the same conversation and files. We checked the saved parent hashes, author text, model settings, user prompts and original notices before starting. We changed the path in the notice and made that path readable in the workspace.

> The file subscriptions/curator/changelog.md has changed since your last turn.

A read-only nontainer mount under the working directory exposed just the original 84-word changelog. The agent could list it, read it with ordinary commands or open it in Python. The original `ws-git show bulletin:changelog.md` route remained available. Mounted files stayed out of the submission and export did not count as a read. The host simulated a subscription with a fixed snapshot and one notice on the next ordinary turn.

## Matched results

The first five rows come from the saved Round 3 runs. Only the last row used new model requests. Controls combine six optional reuse tasks and six unrelated tasks.

| Condition | New service | Older file | Controls | Total | Tool actions | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Silent | 5/6 | 4/6 | 12/12 | 21/24 | 76 | 0.03676 |
| Awareness | 4/6 | 4/6 | 12/12 | 20/24 | 64 | 0.03270 |
| Original pointer | 5/6 | 4/6 | 12/12 | 21/24 | 72 | 0.03770 |
| Inline digest | 6/6 | 4/6 | 12/12 | 22/24 | 61 | 0.03275 |
| Inline overview | 6/6 | 6/6 | 12/12 | 24/24 | 68 | 0.03320 |
| **Mounted pointer** | **6/6** | **5/6** | **12/12** | **23/24** | **76** | **0.03511** |

On the 12 tasks requiring another session, Luna went from 3/6 to 5/6 and Haiku stayed at 6/6. All 11 successes accessed the right service or file. Tool actions on these tasks rose from 51 to 57. Early abstentions can make an unsuccessful condition look cheaper in actions.

| Changelog access on those 12 tasks | Original pointer | Mounted pointer |
| --- | ---: | ---: |
| Read any bytes | 5/12 | 10/12 |
| Full text appeared in tool output | 5/12 | 9/12 |
| Full text for Luna | 0/6 | 3/6 |
| Full text for Haiku | 5/6 | 6/6 |

All mounted reads used the local file. One recursive grep in the offsite project read bytes without displaying the full text. Neither pointer condition saw a changelog read or a cross-session command on any control. A read alone cannot establish whether the text influenced the answer.

## What the traces show

- **Referee adjustments.** Luna previously tried `cat bulletin/changelog.md` and returned null. This time it ran `cat subscriptions/curator/changelog.md` alongside a session listing, called `ws-service get session-10` and wrote the correct scores.
- **Player display names.** The changelog omitted the older membership directory. After reading the changelog, Luna searched sessions for arcade membership, then read `session-03:members.json` with `ws-git`. It had abstained with the original pointer and the inline digest.
- **Expense limits.** Luna listed local files and returned null without opening the changelog or querying sessions. The overview named the older resource and Luna succeeded in that earlier trial.

A local path looks promising for subscriptions. The league example suggests a brief update can prompt wider exploration even when it omits the answer. With one observation per model and task, both gains in one project, and separate runs for the two conditions, the size of that effect is uncertain. The path also became visible in directory listings. To isolate the value of a change notice, keep the mount in both conditions and vary only whether the host announces it. Include repeated updates and older resources.

## Verification and cost

All 24 turns completed. Offline regrading reproduced all 24 outcomes. The completed run used one worker, 99 requests and an estimated $0.03511, with no outstanding reservations. A separate initial launch had three connection timeouts before any tool actions or reported usage. Those attempts are excluded from that estimate. We allowed 30 seconds to connect for the rerun.

The [reproduction instructions](early-studies.md#mounted-changelog-follow-up) use separate local output directories. The offline comparison writes paired results to `runs/round3-mounted/results.jsonl`. Raw conversations and run artifacts stay out of Git.
