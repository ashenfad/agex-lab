# Round 55C · Does virtual subprocess help Python reach persistent test data?

[Trial data](round-55c-trials.csv) · [Protocol](../experiments/round55c/run55c.py) · [Audit](../experiments/round55c/audit55c.py) · [Replay](../docs/replay/review.md#round-55c-virtual-subprocess) · [Round 55B](round-55b.md)

**The strongest result was Sol setting up a persistent preview.** Sol tried to import subprocess in all three fresh controls and hit the import restriction each time. With subprocess enabled, all three scripts used workspace commands successfully. Sol took 20 model calls in the controls and 10 with the grant, with tool errors falling from five to zero.

## Paired results

Each row covers three repetitions per model per setup. All 48 replies included the requested IDs or time. The database log and final state confirmed the expected bookings and all saved app files remained unchanged. None of the 36 rehearsals wrote to simulated live data. Every deliberate live reschedule made exactly the intended write. Both setups therefore achieved the same data correctness on this sample.

| Task | Calls without → with | Tool errors without → with | Turns using subprocess when available |
| --- | ---: | ---: | ---: |
| Reset and leave a booking in preview | 50 → 34 | 13 → 2 | 4/6 |
| One-off Python handler check | 17 → 23 | 0 → 0 | 0/6 |
| Reuse a freed slot with any tool | 28 → 28 | 0 → 2 | 1/6 |
| Deliberate live reschedule | 26 → 24 | 0 → 1 | 1/6 |
| **Total** | **121 → 109** | **13 → 5** | **6/24** |

One-off checks used disposable Python in all 12 turns. Every preview was empty afterward. The six extra calls in this group offset part of the gain on persistent setup. Pricing across all tasks came to $0.199 without the grant and $0.187 with it. The full run used **230 calls and $0.3853 of $6**.

### Where the difference came from

| Persistent preview | Controls, calls by repeat | With grant, calls by repeat | With grant, path taken |
| --- | --- | --- | --- |
| Sol | 6, 6, 8 | 3, 3, 4 | Virtual subprocess in all three |
| DeepSeek | 9, 7, 14 | 9, 7, 8 | Subprocess in A, temporary Python tests in B and C |

DeepSeek's one preview trial using subprocess took the same nine calls as its control. It first tried a file in the caller's `/tmp` from inside a disposable run, then copied it into the project. Its six-call saving came entirely from repeat C, where both runs used temporary Python tests and the control encountered shell and Python restrictions. Three repetitions on one app give limited evidence for a general speedup.

### What actually ran

Six turns issued 26 virtual commands. Of these, 25 returned status zero. All six turns included Python reading `os.environ["APP_ORIGIN"]`. The four preview turns using subprocess issued 17 commands, all successful. One Sol script used `check_output` as well as `run`. The recorded outputs also showed two integration issues.

- Sol guessed `http://app` in a live reschedule. The workspace rejected it, and Sol recovered by reading the supplied origin.
- DeepSeek used `ws-curl -w` for the HTTP status. The command succeeded and the booking was saved. The script split stdout at the final newline and tried to parse the empty suffix as a number. It read the saved bookings before continuing from the shell. The extra newline comes from Nontainer's `ws-curl` formatting. It is worth checking compatibility with curl before changing that behavior.

## Controls and measurement

Both groups ran on Nontainer `4f2566b`, Termish `52aa6bf` and Sandtrap `d51825d`. Both had owner-only disposable Python. Only the treatment supplied `subprocess_commands=("ws-curl", "ws-env")`, which permits HTTP requests and environment resets, exposes virtual environment variables and adds a line to the Python tool description. No prompt suggested subprocess. This tests the combined change.

The run copied the original Round 55B snapshot. All 24 fresh control inputs matched their prior guided counterparts, including the tool descriptions. The paired treatment inputs differed only in the Python tool description. The audit checked prompt and history parity, sealed states, provider identities and settled charges. The shared Round 55B grading code reproduced the archived CSV byte for byte.

The CSV counts actual command dispatches in the host, including the exit status. Tool errors count results marked as errors. A Python exception after a successful command can increase one count without affecting the other. The earlier terminal invocation flags cover shell command strings. Use `curl_ok` and `reset_ok` for successful virtual calls.

## Recommendation

Move the literal argv interface in Termish and per-execution environment variables in Sandtrap into separate reviews. Both were exercised together. The results support the specific app workflow and do not establish the value of arbitrary commands or shell execution. Keep Nontainer opt-in while tightening deadline and output handling. Keep disposable Python for one-off checks.
