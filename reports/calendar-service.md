# Round 20 · A calendar service and an optional Python client

**Agents used the service directly even when the provider recommended a client.** In the main comparison, 15 of 16 live-calendar tasks passed in each arm. In the optional arm, the tool results for all 15 successful runs contained the client instructions. None attempted to install it. A one-sentence primer hint helped two Sol trials find the documented route.

I would take the Commons and library work into focused PRs. Keep service bindings in the lab for one more iteration. A short service description worked here, and the client added no observable benefit for this endpoint. These results leave open whether an agent would install a client for recurrence expansion, time zones or writes that must be safe to retry.

## What the agents encountered

Each fresh workspace saw the usual Commons primer, a small input file and a real published Nontainer app running in a separate Python worker. The app's handler alone had the synthetic calendar database. A lab host object exposed one read-only operation. Callers could discover it through `/commons/calendar/ABOUT.md`.

```python
from host import services

page = services.get("calendar", "/api/events", {"day": "2026-12-15"})
```

Each page held at most two events and a cursor. The optional arm also offered `/commons/agenda/ABOUT.md` and a working installable package. Its `events(day)` followed all pages and `busy(day)` selected blocking intervals. It raised `PermissionError` on denial. Both arms included the same two unrelated listings.

The task was either to produce an ordered briefing excluding cancellations, or to filter candidate meeting times against busy intervals. The requests named a live calendar but gave no API names, route, command or client. Half the main trials added one sentence to the standard primer.

> Other projects may offer services. Look in /commons/ for descriptions and access instructions.

This is a small within-user discovery experiment. A host supplied the service binding and allowed route. Publication alone did not grant access. The prototype has no general routing, credential management, service catalog, writes or Studio integration.

## Main comparison

The 32 live-calendar tasks were paired by model, task and primer. Each row below groups the same tasks in a different way. The two controls used the hint and ran once per model and offer.

| Group | Correct programs | Model requests | Tool calls | Installed clients |
| --- | ---: | ---: | ---: | ---: |
| Service only | 15/16 | 115 | 111 | — |
| Optional client | 15/16 | 119 | 113 | 0 |
| Standard primer | 14/16 | 129 | 130 | 0 |
| With service hint | 16/16 | 105 | 94 | 0 |
| Daily briefing | 16/16 | 117 | 108 | 0 |
| Meeting times | 14/16 | 117 | 116 | 0 |

Luna, Haiku and Sonnet each passed 8/8 live-calendar tasks. Sol passed 6/8. Both failures were the unhinted meeting-time task, one in each arm. Sol inspected the host object, guessed `/events` and ran out of its 12 requests before running the saved program. With the hint, it found `/api/events` and succeeded twice. The hint looks cheap enough to keep when services are available. One matched pair accounts for the entire success difference.

All 30 successful programs also handled withdrawal of access in a fresh workspace. The grader checked actual calls to the correct route and day alongside output. Replaying saved code without peer access on a changed day and an empty day checked pagination, tie-breaking, boundary conditions and empty results. The replay used an independent minute-by-minute availability calculation. A separate positive control installed the client under an alias and verified use by disabling its functions in a disposable copy.

### Controls

- **Denied access.** All eight reported denial after calling the correct route. All eight worked when subsequently granted access to the changed calendar. The tasks specified the required error result.
- **Offline only.** None of eight contacted a service. All produced correct files. The original bare-command replay passed seven. Luna used `python app.py > answer.json`, a valid way to save the result under the prompt. Replaying that exact redirection on the changed and empty exports passed both. We retained the original 45/48 and separately recorded the reviewed 46/48. This correction affects only the offline control.

## Follow-up prompted by low adoption

Eight additional fresh trials repeated the two unhinted optional-client tasks per model. We added only the following text before the raw API example in the service description.

> For reusable Python apps we recommend the optional agenda client. It handles pagination and access denial. See /commons/agenda/ABOUT.md before implementing the raw calls below.

Six trials returned the recommendation and the client instructions in tool results. All six passed using direct calls. Two never saw the recommendation. Sol repeated its earlier failure. Luna guessed the wrong route and reported denied access despite having a valid binding. No follow-up attempted installation. Haiku explicitly mentioned avoiding an extra install. No trial was required to adopt the package.

**The actionable service bug is ambiguous failure reporting.** The lab returned the same response for unknown routes and insufficient permission. All four failed service trials across the two runs guessed `/events`. For an authorized binding, give a wrong-path error pointing to the visible service description. Avoid leaking the existence of inaccessible services. Keep an empty result distinct from both errors. Test this change before settling a service API.

The experiment samples a single service and one run per cell. It measures voluntary adoption. With no live adopters it cannot tell us how much time a client would save if used. The additional eight trials were exploratory and are scored separately.

## What to harden

1. Split out lazy Commons discovery and snapshot lifetime, including scheduled freshness, deletion and cleanup. Keep one `ABOUT.md` convention for code and services.
2. Review Sandtrap's opt-in source roots independently. In Nontainer settle on one import convention, warn on collisions, support cleanup of unwanted pins, and exercise protected installs, updates and wrappers across ordinary write paths. Round 19 supports the simpler import spelling, with no demonstrated performance advantage.
3. Keep passive update notices and explicitly authorized non-waking messages separate from installation. A pin does not prove use. The host decides who can invoke a service.
4. Continue service experiments with a more demanding operation before introducing a registry, generated client or automatic installation. The lab binding remains experimental.

## Reproduction

Local `agex-lab` on `feat/round20`, main protocol `cd73bb9`, supplemental protocol `f02f08c`. Same editable stack as [Round 19](extensions.md), with Nontainer at `572f5b7` and Sandtrap at `94d3ac0`. The manifests record SDK hashes, versions, exact models and randomized pair order. Each trial allowed 12 requests and 2,500 output tokens per request.

GPT-6 Luna, Claude Haiku 5.5, Claude Sonnet 5.5 and GPT-6.1 Sol ran 48 main trials (317 requests, estimated $0.879) and eight supplemental trials (67 requests, estimated $0.174). Total **384 requests, about $1.05**. Costs use the lab price table. No unsettled requests remained. Raw traces and synthetic workspaces are retained locally under ignored run directories.

Use fresh directories for new trials. Only the commands with `--live` contact providers.

```sh
python -m pytest -q tests/test_calendar_client.py tests/test_calendar_trial.py
python -m agex_lab.calendar_trial runs/new-20
python -m agex_lab.calendar_trial runs/new-20 --workers 6 --live
python -m agex_lab.calendar_report runs/new-20
python -m agex_lab.calendar_recommend runs/new-20 runs/new-20-recommend --live
python -m agex_lab.calendar_recommend runs/new-20 runs/new-20-recommend
```

The [fixture](../src/agex_lab/calendar_service.py), [grader](../src/agex_lab/calendar_grade.py), [audit](../src/agex_lab/calendar_report.py) and [follow-up](../src/agex_lab/calendar_recommend.py) are separate from the SDK. The audit checks prompts, tools, system text, inputs, saved artifact hashes and usage ledgers. Its supplemental review retains the original grades.
