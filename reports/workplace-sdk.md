# Workplace replay with Nontainer services

Four offline checks passed on the local Nontainer integration branch, including
one headless Chromium run. This exercises the SDK with hand-written apps and
synthetic data. It measures runtime behavior. It does not measure whether
agents discover or bind services without help. The [Round 24 proposal](round-24-plan.md)
describes the live follow-up.

The [replay](../tests/test_workplace_sdk.py) reuses the [Round 21](workplace.md)
rental counter fixtures, interval helpers and independent minute-by-minute
checker. The dashboard binds Staffing as `shifts` and Inventory as `stock`.
Staffing binds Calendar as `absences` and keeps sick days there. All three
providers offer GET and POST. Each binding is created by `ws-service use`.
The dashboard has no direct Calendar binding. `ws-service consumers` reports
the expected direct consumers.

| Observation | North paid minutes | Flagged pickups |
| --- | ---: | ---: |
| Original records | 870 | 3 |
| Three South units withdrawn and one reservation added | 870 | 5 |
| Worker A also marked sick | 600 | 6 |

- The same live dashboard reflected edits on refresh and returned empty maps
  for an empty day. The checker verified each affected pickup and reason.
- The test scope started empty. After `ws-env reset test --copy-live` the
  first shift edit copied only Dashboard, Staffing and Calendar. The first
  stock edit copied Inventory. `ws-curl --env test` and `ws-pytest` saw the
  same changes. A plain reset cleared the test data. Live rows stayed intact.
- In a separate run, the browser opened after the inventory edits and
  recorded the absence with a click. The page moved from 870/5 to 600/6.
  A subsequent terminal check saw the changed test report.
- Hiding any one provider or withdrawing Calendar's GET route made the
  warm dashboard report `unavailable`. Restoring access recovered the report
  without rebinding. An unavailable provider never looked like an empty day.

One integration detail matters to graders. Termish merges diagnostics such
as `ws-curl: environment live` into the terminal transcript. Piping the body
to `jq` worked. Use `ws-curl -o reply.json` for a clean response file when
parsing from the host.

## Reproduce

Use a checkout of Nontainer with the integrated services and environments
API. The historical lockfile predates that API, so the replay skips there.
The commands below leave the lockfile unchanged. They require no model keys.

```sh
uv sync --locked --extra browser
uv pip install --no-deps -e /path/to/nontainer
.venv/bin/python -m pytest -q tests/test_workplace_sdk.py
.venv/bin/playwright install chromium
AGEX_LAB_BROWSER=1 .venv/bin/python -m pytest -q tests/test_workplace_sdk.py
```
