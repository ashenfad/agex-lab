# Round 21 · A workday across four sessions

**The producers never offered a service. Given documented routes, every consumer built a working live report.** All eight consumers offered a Python client received its instructions in tool results. None attempted to install one.

This is a small pilot with GPT-6 Luna and Claude Sonnet 5.5. There is one run per model and condition. All data is synthetic. The service layer and publication policy are lab prototypes.

## What happened

Each model got four separate sessions in order. The first built a shift scheduler for two rental counters. The second analyzed paid minutes from the populated scheduler. The third built a stock and pickup tracker. The fourth built an operations dashboard that checked each pickup against certified staff coverage and available inventory.

We supplied a bulk import contract to the producers and a report format to the consumers. The prompts never mentioned Commons or a future dashboard to the producers. The system message included the SDK Commons primer, the service convention, and a short example. Models had the app skill, terminal and inline Python. Browser verification ran separately after the turns.

- All four producer apps accepted initial records and subsequent edits through their own POST endpoints and returned the expected records for the selected day. None created a shared directory. We checked producer APIs and page presence. We did not exercise the producers' editing forms.
- All four consumers checked Commons. They made 39 unsuccessful service calls in total, including guesses about names and routes. All four reported the missing data and returned the required unavailable result. Luna's dashboard explicitly left a fallback. Sonnet's dashboard assumed three services, separating reservations from stock.
- Giving the four saved consumers the standard services after the fact repaired **0/4** without another agent turn. This diagnostic changed both grants and listings in the replay environment. Published consumers cannot browse Commons at runtime.

## Controlled comparisons

We restored each model's own provider code, populated fresh databases through the same routes, and supplied controlled Commons listings. All providers passed import checks, so the reference fallback was unused. Each consumer started fresh. The dashboard saw the original analytics checkpoint in every arm. It offered no reusable work.

| Consumer environment | Analytics live | Dashboard live | Client installs | Model requests for consumers |
| --- | ---: | ---: | ---: | ---: |
| Original agent contributions | 0/2 | 0/2 | — | 36 |
| Documented GET routes | 2/2 | 2/2 | — | 32 |
| Same routes plus clients using names | 2/2 | 2/2 | 0/4 | 40 |
| Same routes plus clients using package provenance | 2/2 | 2/2 | 0/4 | 31 |

The controlled intervention provided discovery, documentation **and** authorized access together. It cannot isolate their individual effects. Both client arms used identical descriptions and offered paid-time, certification and stock-balance functions. Only the client lookup differed. The agents used direct calls throughout, so these runs cannot rank the two client implementations. The request counts include UI work and model variation.

The 12 saved applications passed these independent checks after publication with an empty Commons view.

1. Verify exact report JSON and successful reads of the required providers for the requested day. Compare against a minute-by-minute oracle.
2. Mark a worker sick, take three units out of service, and add a reservation through the original providers. Reuse the same published handler without another agent turn. North drops from 870 to 600 paid minutes. Flagged pickups increase from three to six.
3. Verify a genuinely empty day, withdraw each required grant separately, then restore access. Empty results, denial and recovery were distinct in every working app.
4. Check visible data in headless Chromium before and after the edits. All 12 showed the expected paid totals and the six dashboards showed the changed pickup IDs. This is a text check, not an evaluation of visual quality.

Luna's dashboard in the named-client arm used all 16 requests and failed to finish its turn. Its tests tried to import a renamed private helper, `_build_report`, which the sandbox refused. The saved handler and page passed replay. We count **11/12 completed turns** and **12/12 working artifacts** separately.

## What the client experiment established

A single listing can carry `ABOUT.md`, `service.toml`, `pyproject.toml` and a package. The backend remains in `app/api/`. The agent can choose a direct call or install the client.

```python
from host import services

rows = services.get("staffing", "/api/records", {"day": day})
```

A package can instead use the experimental binding below.

```python
from host import services


def records(day):
    return services.for_package(__name__).get("/api/records", {"day": day})
```

[Offline controls](../tests/test_workplace.py) exercised both client shapes with actual installs. The maintainer imported from `shared/`, the consumer installed under an alias, and a published report combined two vendored clients. Only the provenance client survived removal of the name mapping. None of the 12 agent-authored live reports survived that change. This is an artificial lookup failure, not a measurement of how often names will change.

Resolution uses the original session and contribution path, including the source stored in `ws-libs.toml` for installed packages. The package name is a lookup hint. The host checks access independently on every call. The lab bundles `app/`, `vendor/` and the lockfile explicitly. Default SDK publication bundles only `app/`.

The lab accepts a single declared GET route from each approved producer, pins its code using an in-memory publication, and dispatches in a separate process with a read-only database object and no further service binding. The writer and reader share live synthetic records. This avoids recursive calls and prevents a GET handler from using the writer. The prototype rejects ambiguous service names. It has no general registry, cross-user grants, real session lifecycle management or service chains. No changes to Nontainer or Studio are required.

## Next experiment

Keep the four prompts and vary what happens when discovery fails. Compare a concrete producer reminder with a consumer request to the source session for a missing read. Measure whether the owner supplies working access, how many turns recovery takes and what unrelated data it exposes. Keep authorization in the host. Prioritize stable service references for direct callers. Defer automatic installation until a client demonstrates value.

## Reproduce

Use a fresh directory. The first two commands are offline with respect to model providers. The live command sends only lab tasks and workspace material to providers. The pilot used 184 requests across 20 turns for an estimated **$1.55** at the lab's price table. The shared $4 target is an estimate. Each turn allows 16 requests and 4,000 output tokens per request.

```sh
uv run --locked --with nontainer==0.27.0 python -m pytest -q tests/test_workplace.py
uv run --locked --with nontainer==0.27.0 python -m agex_lab.workplace_trial runs/new-21
uv run --locked --with nontainer==0.27.0 python -m agex_lab.workplace_trial runs/new-21 --workers 4 --live
uv run --locked --with nontainer==0.27.0 python -m agex_lab.workplace_grade runs/new-21
```

For optional browser replay, install Playwright Chromium if needed. Replay uses the saved work and makes no model calls.

```sh
uv run --locked --with 'nontainer[apps]==0.27.0' python -m playwright install chromium
uv run --locked --with 'nontainer[apps]==0.27.0' python -m agex_lab.workplace_grade runs/new-21 --browser
```

Inspect `summary.json` and `browser-summary.json` alongside per-turn traces and grades. Keep the default portable lockfile for the historical suite. Running all historical inbox cases with Nontainer 0.27 requires the local agex passive-notes change at `6ceb15b`. Released agex 0.18.0 suffices for this study.
