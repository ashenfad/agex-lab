# agex-lab

How can an agent build on work another agent did yesterday?

This lab gives agents separate conversations, files and applications in a
synthetic business. We change one part of how they work together, then check
what happened to the business. Does the dashboard reflect the new payroll
rule? Did the owner fix the refund bug? Would the tests catch it coming back?

We run [agex](https://github.com/ashenfad/agex) in disposable
[Nontainer](https://github.com/ashenfad/nontainer) workspaces. A *recipe*
combines tools, instructions and timing, such as a reviewer that runs at
night and leaves a report for the owner's next visit.

## Three questions from 60 rounds

| Question | What we observed |
| --- | --- |
| [Can a new session find the right records?](reports/round-35.md) | Adding one example of a recursive file listing cut model calls from 136 to 88 across 16 tasks. Both groups got the requested fields right. |
| [When should projects share files?](reports/round-44.md) | After payroll changed, all four dashboards in shared projects updated immediately. All four that pinned a library caught up when their owners returned. |
| [Where does overnight review help?](reports/round-59.md) | Reviewed teams fixed six of six defects in older integrations and added tests that caught them. Unassisted owners fixed three and protected one. [When owners were already editing the faulty code](reports/round-58.md), review brought no earlier fix. |

These are small, matched studies. The [findings](reports/recipe-evidence.md)
explain the tradeoffs and link to the individual reports.

## Try an overnight handoff

A customer cancels a booking for three items. They paid a single $6
deposit. The app refunds $18. Should a reviewer send the owner a failing
test, or also prepare a patch?

From the repo root on macOS or Linux, run the following with
[uv](https://docs.astral.sh/uv/). This example uses scripted actors and
needs no model key, browser or Docker.

```sh
unset NONTAINER_KV OPENAI_API_KEY OPENROUTER_API_KEY ANTHROPIC_API_KEY
uv sync --locked
PYTHONPATH=experiments/round51:experiments/round58:experiments/round59:experiments/round60 \
  .venv/bin/python experiments/round60/run60.py runs/handoff
```

Look for `reservations verified`. The example reproduced the bug, applied
a reference fix on a copy and confirmed the same test passed. It also
checks payroll and inventory, then delivers both kinds of report to
separate copies of each app. [Inspect the six handoffs](replay.md#inspect-the-handoffs).

The scripted owners only acknowledge the reports. In the [live study](reports/round-60.md),
owners fixed and protected all 12 cases in each group. The issue group used
104 model calls. The patch group used 261, including the agents that
prepared the patches.

## Explore the lab

- [Run offline checks or find an original protocol](replay.md). Start here for setup, dependencies and data requirements.
- [Browse all round reports](reports/README.md), including the [SkillEvolBench pilot](reports/discovery-pilot.md).
- [How we compare recipes](docs/methodology.md) covers paired starting states, independent checks, costs and limits.

Live runs can incur charges and send workspace contents to model providers.
Use synthetic data. Keep raw runs and downloaded datasets out of Git.
