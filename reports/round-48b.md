# Round 48B · Service refresh, one-off requests and file-tool names

[Replay](../docs/replay/integration.md#round-48b-service-and-tool-friction) · [Turn metrics](round-48b-trials.csv) · [Original study](round-48.md)

**All eight dashboards adopted the new booking route with a single
refresh.** In Round 48 all eight had to remove and recreate a binding.
The rerun also delivered eight working dashboards. A difference in the
handoff itself explains why we should be careful attributing that gain
to the commands.

## Matched rerun

We restored the same two Round 47 businesses with their original
conversations, service bindings, data and board. The agent, study code,
prompts and limits were unchanged. The editable Nontainer checkout
included the new commands, HTTP status exceptions, a small pytest subset,
and their instructions. Each turn allowed 60 model calls and a 500,000
byte request guard. Curation stayed off.

Each stock owner supplied one handoff per channel. The same handoff fed
both the manual and automatic branches. Counts under manual and wake
cover booking and dashboard calls together. The seed counts once.

| Model | Channel | Seed | Manual | Wake |
| --- | --- | ---: | ---: | ---: |
| Sol | Notes | 12 | 32 | 33 |
| Sol | Board | 13 | 39 | 35 |
| DeepSeek | Notes | 5 | 31 | 40 |
| DeepSeek | Board | 6 | 41 | 41 |

| Across 20 turns | Round 48 | Round 48B |
| --- | ---: | ---: |
| Complete API and browser checks | 6/8 | 8/8 |
| Dashboards with binding removal | 8/8 | 0/8 |
| Model calls for dashboards | 197 | 167 |
| Model calls for all owners | 351 | 328 |
| Tool results marked as errors | 22 | 4 |
| Estimated cost | $2.4458 | $2.3614 |

The API checks exercised six scenarios per dashboard, including changes
to the source records and empty days. In separate copies we replaced
the responses at each service to verify both live dependencies. Browser
checks changed dates and looked for the boundary pickup. No live
business records changed during authoring.

DeepSeek's board seed now included the exact dashboard field `stage`.
Last time it omitted that requirement and both forks missed it. One
better message can therefore move two scores. We still need a controlled
test that holds an incomplete handoff fixed. Board participants wrote
on the board in all ten turns, and no notes participant posted.
Board pointers ran 563–1,161 characters, full notes 1,911–3,826.

## Which changes helped?

- **Refresh.** All eight dashboard traces contained a successful refresh
  from the original booking owner. Neither model needed to change the
  local name or remove a binding. These are the clearest results.
- **One-off requests.** Both models tried `ws-service call`. Seven turns
  contained 22 GET commands including probes of live and test data.
  This counts command text, including loops and failed attempts, rather
  than successful requests. Most probes inspected business endpoints.
  Only one turn used the command to read the board. Participants already
  had board bindings. In disposable branches a new reader with no
  bindings read the real posts from each saved business, wrote a test
  post, and got HTTP 400 on an invalid test write. The live board and
  workspace head stayed unchanged.
- **Display names.** In both notes forks DeepSeek tried the local alias
  `stock` before using the display name `stock-book`. Five lookups failed
  inside shell batches that ultimately returned success. Tool error flags
  undercount this friction. Keep the lookup unambiguous. Help and the
  unknown-name diagnostic now explain which name to use.
- **HTTP errors.** DeepSeek deliberately tried the prep endpoint without
  a day and saw HTTP 400. Sol and DeepSeek wrote code referring to
  `services.ServiceError`. The shell and Python paths expose status
  without transferring the provider's diagnostics.
- **Tests.** Sol used both literal parametrization and `pytest.raises`.
  For a direct check we restored both first-draft test files from
  Round 48 over the corresponding saved apps, before the model rewrote
  its tests. All 11 and 9 cases passed unchanged. These narrow additions
  cover the observed failure. Fixtures and plugins remain unsupported.

## File-tool naming

DeepSeek made all eight unknown-tool calls in the original Round 48.
Five reversed the file tool names. Two tried `edit` and one tried
`file_read`. We therefore limited the extra paid comparison to DeepSeek.
Sol participated in the complete primary rerun.

For each DeepSeek turn, restore its **immediate parent in the rerun**.
Change the two tool names, descriptions and system guidance, keeping
their schemas, implementation and count fixed. Keep old messages intact.
Each replay gets the same owner history, prompt and incoming notes.
A replay never supplies a handoff to another replay. This measures a
name change for returning agents. Fresh sessions could behave differently.

| Ten matched DeepSeek turns | Current names | `write_file` and `edit_file` |
| --- | ---: | ---: |
| Model calls | 164 | 204 |
| File tool calls | 83 | 115 |
| Unknown tool calls | 0 | 0 |
| Unknown Commons service diagnostics | 5 | 15 |
| Dashboard replays passing API and UI | 4/4 | 4/4 |

Keep `file_write` and `file_edit`. The naming errors did not recur in
either condition. The higher call count with verb-first names includes
extra edits, failed service lookups and an attempt to inspect the
exception class hierarchy in the sandbox. This small single replay per
input cannot tell us that the names caused that difference. All four
replayed dashboards used refresh.

## Verification and limits

The live work used Nontainer `56173f1` throughout. The full test suite
caught a dependency from core into the app layer and a read of private
workspace settings. The final checkout `dfc6b13` supplies the one-off
dispatcher through the configured host factory. It also clarifies display
names in help and errors. We repeated the two test-file probes, the two
unbound reader probes, and all eight main dashboard audits against that
checkout. The dashboard results matched, including both substituted
responses. The diagnostic change has yet to face a live agent.

The primary run and ten independent replays spent an estimated
**$2.5960 of $6** across 532 model calls. All 30 turns completed, the
longest in 32 calls. The ledger reconciled every charge, and the
summary checked every saved input pair. These results cover two
businesses and one ordered handoff scenario with pre-existing board
bindings.

For Round 49, keep the current file names and compare the incomplete
Round 48 board handoff with and without a short shared acceptance brief.
Keep the incoming messages unchanged in both arms.
