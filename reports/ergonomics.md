# Round 7 · Shell and Python ergonomics

**Keep the focused changes.** The 56 matched turns took 171 tool actions, down from 201. All 56 finished within their call limits. The discovery score was unchanged. A manual library copy missed one exact-source check. These trials support a smoother workflow, with no evidence of a higher task score.

## Matched live trials

The comparison uses the [guided Round 6 run](commons-integration.md) and the local Sonnet/Sol spot check. Luna and Haiku each did 18 discovery turns and three install/update pairs. Sonnet 5.5 and GPT-6.1 Sol each did two discovery turns and one pair. The spot check uses the two-project query with 40 listings, a no-match query with 200 and the postage package with a module rename.

We held the user requests, synthetic source fixtures, expected answers, input files, budgets and graders fixed. Guidance and the underlying SDKs changed together. Each update continued its own install history. There was one trial per condition, so these are descriptive comparisons and cannot separate the effect of individual changes. Round 7 used 227 provider calls, estimated at $0.286 from the local pricing data.

| Measure | Round 6 | Round 7 |
| --- | ---: | ---: |
| Discovery exact | 39/40 | 39/40 |
| Discovery actions | 114 | 96 |
| Discovery turns with truncated output | 7 | 2 |
| Install passes | 8/8 | 7/8 |
| Install actions | 59 | 44 |
| Update passes | 8/8 | 8/8 |
| Update actions | 28 | 31 |
| Package submissions passing hidden offline inputs | 16/16 | 16/16 |
| Clean pins | 12/16 | 10/16 |
| Turns completed | 54/56 | 56/56 |
| Turns with shell parse errors | 11 | 1 |
| Turns with blocked runpy imports | 3 | 0 |
| Turns with sys.path errors | 3 | 3 |

| Agent | Actions before → after | Round 7 observation |
| --- | ---: | --- |
| Luna | 95 → 77 | Tried JSONL in six turns. Hand-copied all three packages. |
| Haiku | 74 → 65 | Still tried changing sys.path on each install, then recovered. |
| Sonnet | 13 → 14 | Used a loop and managed both package turns. |
| Sol | 19 → 15 | Switched to terminal Python for the saved script. An unsupported shell if caused a retry. |

Haiku found the correct pair of session IDs at eight listings but added Markdown and prose to a JSON-only answer. Luna added `__all__` to gatepass during a manual copy. That script passed both the shown and hidden inputs but failed the byte-for-byte Python source check. All ten managed submissions had clean pins. The two remaining truncations came from dumping the entire 200-row JSONL catalog without filtering.

## Direct checks

- Replayed the 11 previously refused loop commands and one command containing `find -prune` in fresh fixture workspaces. Ten completed successfully. One loop ran before a later `xargs` invocation tried to launch an unavailable `sh`. One command required unsupported `$(...)` substitution to form its list.
- With 200 listings, `ws-commons ls --jsonl | grep -i loyalty` returned eight complete records. Filtering the single-line JSON array still hit the 32,000-character output limit. Plain text is also suitable for grep.
- A script can check `Path(postage.__file__).resolve()` against the vendored path. The same attribute on the host's JSON module remains blocked. Mutable sys.path and runpy remain unavailable.

## Local reproduction

Use the local Termish `174361c`, Sandtrap `e64d48b` and nontainer `835083d` checkouts beside this repository. Keep the original Round 6 artifacts in the two input directories. The live command sends synthetic inputs and model histories to the configured providers and has a shared $1 estimated spending target. The report command only reads local runs and regrades them.

```sh
UV_PROJECT_ENVIRONMENT=runs/round7-editable uv sync --locked --python 3.13
uv pip install --python runs/round7-editable/bin/python --no-deps -e ../termish -e ../sandtrap -e ../nontainer
runs/round7-editable/bin/python -m agex_lab.ergonomics runs/round6-guided runs/round6-sonnet-sol runs/new-round7 --workers 4
runs/round7-editable/bin/python -m agex_lab.ergonomics_report runs/round6-guided runs/round6-sonnet-sol runs/new-round7
```

The saved output is in `runs/round7`. Use that directory for the offline report. After all 56 live turns, the final source check flagged a changed Termish digest. Ruff wrapped the parser's final `found.fail` call over three lines during the run. Reversing that formatting in memory reproduced the original package digest exactly, and both Python syntax trees were identical. We preserved the original manifest and verified every saved grade against the final sources. The offline report retains the source-change warning.

The next useful measurement is whether consumers voluntarily preserve provenance when an upstream directory changes. Track clean pins separately from working offline code.
