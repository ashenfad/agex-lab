# From the Commons trials to the SDK

## How to read the results

- [Authoring](authoring.md) and [advertising](advertising.md) separate the choice to share something from the decision to package it. A plain description is useful even without an installable artifact.
- [Upstream changes](upstream.md), [communication](communication.md) and [standing permission](standing.md) ask whether consumers learn of a change, have authority to take it and preserve their own behavior. Notice delivery, approval and adoption are separate outcomes.
- [Managed libraries](extensions.md) compares import paths and write protection. A receipt or an installation cannot establish whether the application calls a package. The offline checks change one dependency in a disposable workspace and look for a change in behavior.
- [Calendar services](calendar-service.md) tests an independently authorized binding. There is no evidence yet that a thin pagination client earns an installation.

## Replaying the studies

With the [locked packages](../replay.md#released-packages), run `uv run --locked pytest -q tests/test_communication.py tests/test_standing.py` to check the Round 17 and 18 inbox behavior offline. The tests cover SDK delivery and verify that the agent receives held notes before the next prompt, even without a tool call. The [original trial environment](communication.md#reproduction) used editable SDKs.

Enabling Commons includes discovery, managed packages, ordinary Python imports and consumer lookup. A maintainer can see eligible sessions that pinned its packages. Direct messages still require a separate grant.

An installed pin automatically receives passive updates through the workspace inbox. The Round 17 silent and direct-only controls suppress the library event hook inside the lab. The trace checks verify exactly which events reached each trial. Round 17B also removes the default changelog advice before adding the assigned guidance. The lab seeds previously edited dependency trees as a host before the trial.

New Python fixtures use optional `pyproject.toml` metadata. The historical SDK keeps the original `commons.toml` fixtures for the communication trials so their content hashes remain unchanged.

The original runs used experimental SDK revisions. The SDK hashes in each run manifest identify the code used at collection time. The earlier projected `libs/` and writable-vendor arms require the original experimental branches. A run on the new SDK is a new condition. Never replace a frozen manifest to make a later run compare equal. Preserve the collection commits and use fresh output directories. Raw model traces, ledgers, generated workspaces and local SDK archives stay outside Git.

## Next test idea · Common free intervals

[Calgebra](https://github.com/ashenfad/calgebra) models calendars as sets of intervals. Its workday example suggests a stronger reason to reuse a library than handling a page cursor.

Ask a coordinator for the earliest three 90-minute windows for a team in different time zones. Each person has recurring local work hours, a lunch break and individual appointments. The room has its own calendar and needs a 15-minute cleanup buffer. The query crosses a daylight saving transition. Then have a returning session adapt the same program to require a meeting organizer and any two other attendees.

Give both arms the same raw service, time-zone data and access. Offer one arm a reviewed package with composable interval operations. Both arms need enough information to solve the problem independently. Keep the client optional. Avoid giving the library a single function that directly answers the task.

Grade against an independent minute-grid oracle on small, bounded queries. Include touching endpoints, repeated local times, overlapping appointments, an unavailable participant, an empty intersection and denied access. Check the selected people remain available for the entire meeting. Count discovery, installation, actual calls, regressions, total requests and effort on the second change. Record the cost of producing and maintaining the library separately. This is a proposal for a future run.
