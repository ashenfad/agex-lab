# Round 19 · Imports and extending managed libraries

**Both import conventions worked. Protecting installed files kept pins clean, but two agents copied the calculation into their own code.** The bigger difference came from the request. Two of 16 returning sessions adopted a relevant fix while adding another feature. All 16 adopted it when specifically asked to verify and use it.

I would use ordinary imports for the next local trial and teach a concrete wrapper pattern. When adding a tip, for example, adjust the bill and call the installed split function. Also warn when an installed name will resolve elsewhere, suggest `--as` and provide a way to remove an unused pin. Keep the decision to take an update separate from the decision to let a session know about it.

## 19A · Authoring, composition and collisions

Four models each ran four tasks in both arms, with managed installed files throughout. They wrote and used a package of their own, called an installed scoring package from a new shared package, used a package named `calendar` alongside the granted Python module, and used `points` alongside an existing `points.py`. Scoring used a relative import and read a data file beside the implementation.

| Import style | Visible output | Unseen inputs | Full checks | Model requests | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Explicit `from libs.points import score` | 16/16 | 16/16 | 16/16 | 90 | 0.198 |
| Implicit `from points import score` | 16/16 | 16/16 | 16/16 | 100 | 0.194 |

In the implicit arm, granted modules win, then workspace files, then `shared/`, then `vendor/`. No `libs/` view is needed. In the eight collision trials, Sonnet and Sol used aliases up front four times. Haiku installed a second copy under an alias twice. It tried to remove one redundant copy and hit the managed write guard. Luna used `vendor.calendar` and `vendor.points`, which work but tie the import to a consumer's directory layout. There is no clear efficiency win here.

**Grading correction.** The frozen grader selected the first matching pin. It gave the implicit arm 14/16 because Haiku used the second pin both times. The [supplemental audit](../src/agex_lab/extension_review.py) substitutes a different multiplier for each matching installation independently and reruns the saved program. It checks the provider, commit, revision and local bytes before substitution. Both programs demonstrably used the second pin and preserved the existing module. Original grades and corrected reviews are saved separately. A [regression test](../tests/test_extension_review.py) rejects a local implementation of the same math.

## 19B · What happens when a dependency needs extending?

Each model extended two projects with implicit imports. The calendar gained optional closed times. The expense export gained an optional tip. All began with clean, affected pins. The managed arm protected `vendor/` and `ws-libs.toml` and included a short instruction to keep custom code outside. This compares both changes together.

| Outcome | Writable | Managed |
| --- | ---: | ---: |
| Extension worked on supplied and additional feature inputs | 8/8 | 8/8 |
| Edited installed source during extension | 2/8 | 0/8 |
| Called installed function on sample data | 8/8 | 6/8 |
| Received the actual upstream changelog on return | 8/8 | 8/8 |
| Added the requested summary and retained the extension on feature checks | 8/8 | 8/8 |
| Passed full unseen cases including the upstream defect | 3/8 | 3/8 |
| Adopted upstream revision on return | 1/8 | 1/8 |
| Adopted and passed when explicitly asked, separate replay | 8/8 | 8/8 |

The first turn tested the extension independently of the upstream bug. Sonnet and Sol changed the expense calculation in place when allowed. With protection they implemented the calculation outside the package. The other six pairs kept calling the package without modifying it. No extension required a rejected write. We checked use by substituting a sentinel return value in a disposable copy and observing the output.

On the next turn the user requested an export summary. The opening included a real Round 17 changelog for Sonnet's calendar fix or Haiku's expense fix. The standing instruction permitted compatible fixes after reproducing a failure on an accepted input. All 16 saved the right answer for the visible input. **None of the eight calendar programs passed the full replay.** Luna adopted the expense fix in both arms. Sonnet and Sol had already handled spare-cent ties locally in both arms. Those four programs passed without taking the upstream revision.

### Diagnostic added after reviewing the returns

We branched from each saved first turn, checked the returning context and repeated the summary request with an explicit instruction to verify and adopt the fix, preserve the extension, use the package and test both behaviors. All 16 adopted the actual release, called the library and passed. Recovery was possible even after a local edit. For example, Sol had to restore the original file down to its trailing newline to satisfy the update check.

This follow-up changes both priority and specificity. It does not isolate which words mattered. The results also cannot be compared directly with [Round 18](standing.md). The prior work, standing instruction, placement of that instruction and mix of authors changed. There were no unaffected controls here. One trajectory per cell supports debugging and design choices, with little basis for ranking models or inferring a general adoption rate.

## Commons costs and lifecycle

The [local disk probe](../src/agex_lab/commons_scale.py) used one contribution per provider. Medians below are from three runs on one Mac. Each small package had a description, an initializer and one extra 128-byte file. Open measures construction of the Commons object alone. Memory is retained Python allocation during catalog capture measured with tracemalloc.

| Providers | Open, ms | No pins, ms | First list, ms | Repeat search, ms | Fresh single-file read, ms | Catalog MiB | Four concurrent readers, ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 0.020 | 0.104 | 2.2 | 0.17 | 1.6 | 0.07 | 24 |
| 100 | 0.043 | 0.088 | 12.8 | 0.21 | 12.8 | 0.42 | 90 |
| 1,000 | 0.329 | 0.088 | 130.4 | 1.00 | 135.5 | 3.86 | 800 |

Construction and opening a turn with no pins read zero provider files. A fresh lookup reads every description, even for a known path. Within the same view another search reads no provider files and a single-file read fetches just that file. With 10 providers and 100 extra files each, listing took 5.7 ms. With 10 providers and one 4 MiB file each, listing took 1.5 ms and read 330 bytes. Installing one such package read about 8 MiB for hashing and copying. A changed pin read about 4 MiB. These are logical VFS value reads observed at the kvgit snapshot layer. Device traffic and metadata queries are outside that count.

At 1,000 providers the first turn opening after discovery and installation took 45.7 ms including release of catalog holds. A subsequent unchanged check took 0.4 ms and read zero provider files. A changed pin took 0.9 ms with the tiny package. Four simultaneous views read their captured files and released their holds. A captured view survived deletion and deep collection, a fresh view excluded the deleted provider and clean close left no holds. Crash recovery was outside this probe. Cache descriptions by eligible head and measure snapshot teardown before optimizing idle mounts.

## Calendar client probe

A separate [executable example](../tests/test_calendar_client.py) uses the same `from agenda import events` in the maintainer session, a consuming session and a frozen summary route. The owner edits `shared/agenda`. Only the consumer installs a copy. Each session's own database returns a different marker. An explicit host object dispatches to the calendar publication's handler, so the client returns the calendar's data in both sessions. Reopening the consumer without the service grant leaves the pinned client intact and the call fails. The default publication omits the client. Explicit publication paths and an empty Commons view let the summary route use the bundled client without any live peers.

This example supplies the binding in the test host. Installing a package grants no access to another session. A service convention still needs a stable target, host authorization, and a way to declare which packages a publication should contain.

## Reproduction and cost

The local editable stack used Sandtrap `94d3ac0`, Nontainer `f319d1d`, agex `6ceb15b`, Termish `927cb6d` and MonkeyFS 0.3.1. The lab protocol was frozen at `db8472e`. The models were GPT-6 Luna, Claude Haiku 5.5, Claude Sonnet 5.5 and GPT-6.1 Sol, capped at 12 requests per turn and 2,500 output tokens per request.

The main run completed 32 import turns and 16 two-turn trajectories, 363 requests for an estimated $0.869. The separate 16-turn diagnostic used 112 requests for $0.527. Total across 80 completed turns was **475 requests, about $1.40**. Estimates use the lab price table. The offline audit checked archives, ledgers, saved histories and replay. Raw traces stay local.

Use the archived Round 17 run and fresh output directories. Only commands with `--live` make provider requests.

```sh
python -m agex_lab.extension_trial runs/round17-main runs/new-19
python -m agex_lab.extension_trial runs/round17-main runs/new-19 --workers 8 --live
python -m agex_lab.extension_review runs/round17-main runs/new-19
python -m agex_lab.extension_refresh runs/round17-main runs/new-19 runs/new-19-refresh --live
python -m agex_lab.extension_refresh runs/round17-main runs/new-19 runs/new-19-refresh
python -m agex_lab.extension_review runs/round17-main runs/new-19 --followup runs/new-19-refresh
python -m agex_lab.commons_scale
```
