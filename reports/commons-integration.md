# Round 6 · The local nontainer implementation

**The SDK can replace the lab commands in these tasks.** Discovery scored 35/36 twice, the same as the [prototype](commons-discovery.md). All 20 submissions that used managed vendoring across the two runs had the right source, pin and file contents. Four more submissions used manual copies. The clearest improvement came from fixing how terminal Python launches files.

## Offline comparison

We regraded all 36 Round 5 package scripts, including the manual-copy conditions, with hidden inputs in fresh workspaces without the commons. The original wheel passed 24. The editable build passed those same 24 plus eight more. Four scripts still depended on access to `sys.path`.

The terminal bridge now passes the absolute virtual `__file__` for a script while preserving the spelling of `sys.argv[0]`. Inline and stdin programs keep their old behavior. Sandtrap 0.5.8 already accepts the filename as an input.

## Live comparison

Each run used GPT-6 Luna and Claude Haiku 5.5, six discovery scenarios at 8, 40 and 200 listings, and three packages per model with an initial install and a follow-up update. We reused the prompts, IDs, input files, call budgets and graders. Each update continued its own install's history. Each SDK run used its own agent guidance. The commands read real committed kvgit snapshots, with a detached producer store so the Round 5 runner and its separate discovery history stayed frozen.

| Condition | Discovery | Search attempted | Discovery actions | Package tasks passed | Offline | Correct pins | Package turns completed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Round 5 command and managed arms | 35/36 | 36/36 | 87 | 6/12 | 7/12 | 12/12 | 10/12 |
| SDK | 35/36 | 32/36 | 100 | 9/12 | 11/12 | 12/12 | 9/12 |
| SDK with import example | 35/36 | 36/36 | 100 | 12/12 | 12/12 | 8/12 | 10/12 |

The package grader requires the displayed answer, unmodified input, correct Python sources and a successful offline run on unseen inputs. It scores saved files even if the turn stopped at the call limit. Pins and full-tree integrity are measured separately. Search attempts come from terminal command text. Across both new runs the estimated spend was $0.180 for 430 provider requests, with no outstanding reservations.

- In both SDK runs the discovery miss was Haiku on a no-match query. At 200 listings it ran out of calls. At eight it correctly explained that no session fit but missed the JSON-only response format. No positive query failed. The real command needed more tool actions than the prototype.
- On the first run Haiku tried to modify `sys.path` in all three installs and exhausted the ten-call budget. All six updates passed, including removal of obsolete Python files.
- We clarified the mounted path, showed a normal import in the primer and printed a package-specific import on install or update. In the second run both models passed the file checks on every package. Two initial turns still exhausted their budget. All three Haiku installs still encountered a path error. Luna copied two packages by hand and kept them unmanaged on update.
- These are small sequential trials with changed guidance and ordinary model variation. They demonstrate feasibility. They do not establish a causal benefit from the hint, or a preference for a package manager. Keep file copying available. Measure pin adoption separately from user-visible success.

## Reproduce locally

Use the nontainer `feat/commons-pilot` checkout beside agex-lab. The separate environment keeps the old wheel and locked protocols available. The live command sends synthetic tasks and previous agent output to both providers and uses the lab's $1 spending target per run. It requires the completed Round 5 artifacts and provider credentials. Choose a fresh output directory for a new SDK revision.

```sh
UV_PROJECT_ENVIRONMENT=runs/commons-editable uv sync --locked
uv pip install --python runs/commons-editable/bin/python --no-deps -e ../nontainer
runs/commons-editable/bin/python -m agex_lab.integration runs/round5 runs/new-sdk --workers 4
runs/commons-editable/bin/python -m agex_lab.integration_report runs/round5 runs/new-sdk
```

The last command runs offline. For the two saved local runs use `runs/round6 runs/round6-guided` in place of `runs/new-sdk` in the report command. Each live manifest records SDK and lab module hashes. The final SDK checkout has a private field rename after these runs to satisfy the layering test. The original artifacts remain local and unchanged.
