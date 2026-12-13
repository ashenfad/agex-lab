# Round 11 · Python runtime and testing

**Keep the runtime changes and make the testing advice conditional.** The strongest evidence comes from running the exact same saved programs again. Three more Round 10 apps worked with the updated runtime. In fresh sessions the models got more turns finished with fewer actions than in the teaching phase, but two fewer submissions passed. The two newly failing submissions were Haiku calendar cases.

## Matched live trials

Each column covers the same 48 combinations of model, task and reuse primer. The first column reuses [Round 10](reuse-primer.md). Teaching adds an existing test command and a hint to the lab on the original SDKs. Updated keeps that intervention and changes the SDKs.

| Outcome | Round 10 | Teaching | Updated |
| --- | ---: | ---: | ---: |
| Passing submissions | 40/48 | 46/48 | 44/48 |
| Luna | 12/12 | 12/12 | 12/12 |
| Haiku | 8/12 | 10/12 | 8/12 |
| Sonnet | 12/12 | 12/12 | 12/12 |
| Sol | 8/12 | 12/12 | 12/12 |
| Turns recorded as completed | 39 | 40 | 42 |
| Saved apps passing fresh execution | 30/36 | 34/36 | 32/36 |
| Trials with a targeted diagnostic | 14 | 17 | 0 |
| Trials using `ws-pytest` | 0 | 27 | 27 |
| Trials with test collection errors | 0 | 16 | 8 |
| Saved suites passing offline | — | 24/27 | 25/27 |
| Tool actions | 275 | 305 | 272 |
| Model calls | 314 | 345 | 312 |
| Estimated USD | $1.0044 | $0.9973 | $0.9403 |

The two new batches cost an estimated **$1.9376** across 657 calls. Both ledgers reconciled with no outstanding reservations. We ran one fresh session per cell, with no replications. The paired live results describe these particular samples. An agent can make different choices on the same prompt, and the SDKs can change the automatically advertised capabilities. We cannot isolate the causal effect of each change from these totals.

### What changed for the agents?

- **Sol** completed 6, 9 and 12 turns respectively. Its tool actions fell from 101 to 93 to 77. In the updated run all nine application tasks had a passing test suite. Two trials first asked for unsupported fixtures. Sol recovered in both.
- **Luna** delivered every answer, yet only 7 of 12 turns finished in the updated run. Two of its saved suites failed because the expected answers included a meeting overlapping a busy interval. The programs agreed with the independent grader. Asking for extra tests can consume the remaining budget even when the answer is correct.
- **Haiku** hit `sys.path` in all eight updated trials where it used `ws-pytest`. All eight had collection errors and all eight saved suites eventually passed in replay. Three of those apps still treated fixed busy intervals as taking priority over openings, which the example could not distinguish. A fourth trial, the informational game, left only the input file.
- **Sonnet** delivered every answer in all three phases. It used the test command once across the two new phases and continued to solve the tasks independently.

The targeted count looks for the original shell refusal of `if`, denied `copy`, `argparse`, `tempfile` and `sys` imports, missing `sys.exit` and missing `__file__` in tool results. A trial counts once even if an error repeats. This count covers only those specific messages. In the updated batch nine trials encountered unavailable `sys.path`, two had fixture errors, one tried `import pytest` and three encountered malformed tool arguments. These counts overlap. Neither new phase showed the previous `subprocess` import or `unittest.TestCase` errors.

## Holding the code fixed

We checked the saved tree and trace digests before comparing results. For each of the 36 application tasks we ran `python app.py` in fresh workspaces against the example and two hidden batches, without any saved answer. We also ran `ws-pytest -q` on saved workspaces containing Python tests under `tests/`.

| Unchanged artifacts | Original SDKs | Updated SDKs |
| --- | ---: | ---: |
| Round 10 apps | 30/36 | 33/36 |
| Teaching apps | 34/36 | 34/36 |
| Teaching suites | 24/27 | 25/27 |

The two Sol game programs using `argparse` and Haiku’s near-match procedural calendar using `sys.exit` now pass. The corresponding Haiku teaching trial also gained a passing suite. No previously passing app or saved suite regressed in this replay. The three remaining Round 10 failures implement the competing calendar rule. Replaying a program cannot retroactively supply a missing answer file to a live session.

## Did library reuse change?

| Reuse primer | Submissions passed out of 16, original → teaching → updated | Verified dependencies out of 8 compatible trials | Updated passes using that dependency |
| --- | ---: | ---: | ---: |
| Informational | 13 → 14 → 13 | 0 → 0 → 0 | 0 |
| Procedure | 13 → 16 → 16 | 2 → 5 → 4 | 4 |
| Procedure + rationale | 14 → 16 → 15 | 4 → 5 → 4 | 4 |

We used the [same dependency check](reuse-primer.md#how-we-counted) as Round 10. Removing a clean, current vendored dependency had to change execution on a hidden input. On the updated runtime, Luna and Sol each adopted all four suitable libraries in their guided trials. Neither guided variant has a clear advantage here.

Luna also adapted the incompatible calendar helper in the teaching rationale trial. It converted each fixed busy interval to a one-off series so the helper would subtract openings from it. That solution passed both hidden batches. A future study should reward successful adaptation as well as sensible rejection. No trivial task triggered a lookup in any phase.

## What we changed

The lab enabled `ws-pytest` and appended the following to each of the three reuse primers. We changed these together and left the production primer alone.

> Run the requested program and verify its output before writing additional tests. Use ws-pytest with plain assert statements in `tests/test_*.py` for unit tests. Test functions directly rather than launching subprocesses.

We preserved the user prompts and task inputs from Round 10, including the near-match helper and the trivial array count. We kept the same seeded job order and 12-call limit with up to 3,000 output tokens per call. The four models were `gpt-6-luna`, `claude-haiku-5-5`, `claude-sonnet-5-5` and `gpt-6.1-sol`. Each batch had four workers and a $3 target. A passing submission needs a correct saved answer with unchanged input and, for apps, both hidden batches. We score artifacts independently of the turn status.

| Local repository | Original | Updated | Scope |
| --- | --- | --- | --- |
| Termish | `174361c` | `12b77f8` | Bounded `if`, `elif`, `else` and `fi` in Python and TypeScript |
| Sandtrap | `e64d48b` | `dcfc1a0` | Virtual temporary files and directories, opt-in script exit status including worker transport |
| nontainer | `835083d` | `774a3db` | Local CLI argument parsing and exits, data-only copying, virtual tempfiles, script context for tests |

We added the `ws-pytest` script context after seeing collection failures in the teaching batch, before starting the updated batch. Test files receive `__file__` and synthetic `sys.argv`. An explicit exit interrupts the suite. Dud keeps using its guest standard library. The matched study used the local executor. These are subsets of the standard library. For example, the parser omits custom actions and file expansion, and copying rejects custom objects. We left subprocess execution and `unittest.TestCase` unavailable.

## Initial recommendation

Try a shorter hint before expanding the test runner. Make tests optional, show a direct import and explain what the command accepts.

> Run the requested program and verify its output first. If you add tests, import the app directly (`from app import solve`) and run `ws-pytest` on plain `test_*()` functions with `assert` in `tests/test_*.py`. The workspace is already importable. Skip `sys.path` edits, `import pytest` and fixtures.

A focused follow-up could compare that hint against the current one with Luna and Haiku. Check whether Luna finishes more turns and whether Haiku collects tests on the first try. Keep the hidden calendar priority cases independent of model-written tests. The shared-library question worth testing next is whether an adopted dependency saves work after an upstream change.

## Follow-up · Making tests optional

We repeated the 24 Luna and Haiku trials on the updated SDKs, preserving the Round 11 task inputs, catalog, tool availability, original order within this subset and all three reuse primers. We replaced the last teaching paragraph with the following text.

> Run the requested program and verify its output first. If you add tests, import the app directly and use `ws-pytest` with plain assertions. The workspace is already importable. Skip `sys.path` edits, `import pytest` and fixtures.

Both versions still ask for verification. The CLI tasks themselves ask the model to build and test the program. We varied only the additional guidance on how to do so. This trial used the lab primer and left the nontainer defaults alone.

| Outcome | Previous hint | Optional tests |
| --- | ---: | ---: |
| Passing submissions | 20/24 | 18/24 |
| Luna turns completed | 7/12 | 10/12 |
| Haiku turns completed | 11/12 | 11/12 |
| Luna trials using `ws-pytest` | 9 | 4 |
| Haiku first runs with collection errors | 8/8 | 4/8 |
| Saved suites passing in a fresh workspace | 15/17 | 7/12 |
| Trials with missing fixture errors | 0 | 5 |
| Trials with denied subprocess imports | 0 | 2 |
| Tool actions | 173 | 156 |
| Estimated USD | $0.1334 | $0.1225 |

The 177 new calls reconciled with no reservations left. Luna finished more turns and Haiku collected tests more often on the first attempt. The revised wording dropped the explicit advice to call functions directly instead of launching subprocesses. Two Haiku trials tried to import `subprocess`. Two suites failed in fresh workspaces because they assumed `/tmp` existed. Both passed when I created the directory before rerunning. The table retains the original results.

Luna passed all nine app tasks. Its count task lost an answer after verification, as described below. Four Haiku calendar programs matched the competing priority rule, including one that installed and used the incompatible library unchanged. A Haiku game turn was recorded as completed with only its input file. Test a compatible and an incompatible change in the next maintenance experiment, and grade the updated behavior independently of the agent's own tests.

I would keep the optional framing in the lab and retain direct function testing advice in future experiments. This small comparison gives mixed results for the full paragraph. I would hold off on changing the production primer.

### A delayed write after a failed script

The Luna procedural count trace showed a rejected `print(file=...)`, a successful `file_write` of `7` with a newline, and a successful readback and assertion. The archived answer was empty. Replaying that sequence and forcing garbage collection after verification reproduced the empty file. Collecting immediately after the failure and before the replacement write preserved the corrected answer.

The following standalone probe demonstrates the same problem with a nonempty stale buffer. It printed `b'old'` in the locked environment, the original editable environment and the updated editable environment. The expected result is `b'7\n'`. MonkeyFS 0.3.0 persists buffered virtual files on close, including finalization. A failed execution can leave a file awaiting finalization after the next tool call. A fix should ensure that earlier commands cannot overwrite later edits. The trace does not record the original collection time.

```python
from contextlib import closing
import gc
from nontainer import Store

with closing(Store(memory=True)) as store, store.open("demo") as ws:
    gc.collect()
    gc.disable()
    try:
        result = ws.terminal(
            """python -c "f = open('answer.json', 'w'); f.write('old'); raise ValueError()" """
        )
        assert result.exit_code == 1
        ws.files.write("answer.json", "7\n")
        assert ws.files.get("answer.json") == b"7\n"
        gc.collect()
        print(ws.files.get("answer.json"))
    finally:
        gc.enable()
```

With the updated environment described below, rerun the audit with the following command. Add `--live --workers 4` and choose a fresh output directory to repeat the provider calls.

```sh
runs/round7-editable/bin/python -m agex_lab.optional_tests runs/round11-runtime runs/round11-optional
```

## Reproduction

The live phases require the Round 10 artifacts and provider keys. The report commands work offline. The local run directories contain model output and are ignored by Git. Use a new pair of output directories for a fresh comparison. Keep the Round 10 directory intact.

We used Python 3.13, the lab lockfile with agex 0.18.0 and editable SDK installs. Start from the lab with the three sibling repositories on the updated commits above. For a fresh setup, extract the original sources into empty directories.

```sh
for pair in termish:174361c sandtrap:e64d48b nontainer:835083d; do
  repo=${pair%:*}
  ref=${pair#*:}
  mkdir -p "runs/round11-base/$repo"
  git -C "../$repo" archive "$ref" | tar -xf - -C "runs/round11-base/$repo"
done
for env in runs/round11-teach-env runs/round7-editable; do
  UV_PROJECT_ENVIRONMENT="$env" uv sync --locked --python 3.13
done
old=runs/round11-teach-env/bin/python
new=runs/round7-editable/bin/python
uv pip install --python "$old" --no-deps -e runs/round11-base/termish -e runs/round11-base/sandtrap -e runs/round11-base/nontainer
uv pip install --python "$new" --no-deps -e ../termish -e ../sandtrap -e ../nontainer
```

Run the teaching report first. It saves the baseline scores and hashes used in the second report. Omit both `runtime_trial` commands for offline analysis of completed runs.

```sh
"$old" -m agex_lab.runtime_trial runs/round10 runs/round11-teach --workers 4
"$old" -m agex_lab.runtime_report runs/round10 runs/round11-teach
"$new" -m agex_lab.runtime_trial runs/round10 runs/round11-runtime --teaching runs/round11-teach --workers 4
"$new" -m agex_lab.runtime_report runs/round10 runs/round11-teach --runtime runs/round11-runtime
```

The first report writes `runtime-baseline.jsonl` in both original-runtime directories. The second writes `results.jsonl`, `round10-replay.jsonl` and `round11-teach-replay.jsonl` under `runs/round11-runtime/`. The audit checks the study manifests, requests, artifact hashes for the paired replays, provider outcomes, listing provenance and cost ledgers.
