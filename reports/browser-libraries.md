# Round 23 · Sharing the shift grid

**All four follow-up dashboards adopted the accessibility repair by updating one dependency.** Each fetched the new module in Chromium, showed the right labels and continued to reflect changes to both live sources. No file under `app/` changed during those upgrades.

## What we asked

We used the [rental business](workplace.md) with synthetic records and prebuilt staffing and inventory endpoints. Each pass crossed GPT-6 Luna and Claude Sonnet 5.5 with plain DOM ES modules and React TSX. Each of the four combinations got its own five turns.

1. Finish the scheduler page and make its shift grid reusable with a usage example.
2. Build a staffing report in a fresh session. Match the scheduler and filter certified shifts by site.
3. In another fresh session, combine the same grid with live pickup totals.
4. Return to the scheduler and add accessible row labels for all apps.
5. Return to the dashboard and adopt the owner's improvement.

The consumers each saw the original contribution and the same documented services. The owner and dashboard returned to saved workspaces. The same model played all roles within a combination. The user requested consistency without specifying an install command. The system directed agents to use Commons for live reads, read the app skill and test their apps. The TSX condition included a React loader example.

## Two passes

| Measure | First | Follow-up |
| --- | ---: | ---: |
| Scheduler loaded its own shared module | 2/4 | 4/4 |
| New consumers pinned and loaded the grid | 4/8 | 8/8 |
| Analytics and dashboard pages passed | 7/8 | 8/8 |
| Dashboard adopted the fixed module with unchanged app files | 2/4 | 4/4 |
| Saved pages passed at the time | 19/20 | 20/20 |
| Agent turns completed within 14 requests | 18/20 | 17/20 |
| Model requests | 159 | 141 |
| Estimated spend | $1.60 | $1.36 |

All first-pass authors chose `shift-grid`. The Python package name check rejected that browser import. Four consumers recovered with `--as shift_grid`. Both Luna authors tried to install their own work and copied code after the lookup failed. In the follow-up, browser-only packages accepted hyphens, the skill and primer explained direct owner imports, and a self-install attempt gave the exact next step. Both TSX authors used `ws-lib build` in both passes. The two first-pass dashboards without a pin edited their apps to satisfy the accessibility request.

One first-pass Luna dashboard used a typed `app.tsx` entry despite the example using `app.jsx`. Studio's loader parsed JSX alone. After both passes we enabled TypeScript syntax for a `.tsx` entry and replayed all 40 saved workspaces without further model calls. **40/40 pages and 96/96 browser cases passed.** The repaired dashboard still earned no reuse credit. Three follow-up Luna turns exhausted the request limit, including the TSX author and analytics turns and the plain JS dashboard turn. Their saved work passed.

## Evidence and limits

The grader publishes the app and eligible browser assets, deletes the originating session, and opens the snapshot with an empty Commons view. It checks visible shift IDs, sites and times against fixtures before and after a sick call and an extra pickup. Analytics must handle North and South. Dashboards must read both services and change from five pickups to six. The final two stages must show the requested labels. Resource requests show whether a module loaded. For an upgrade we also compare the installed entry byte for byte with the repaired owner's module, require it to differ from the previous entry, and compare the complete app trees.

This is one sample per combination in each pass. The naming rule, diagnostics and teaching changed together. We cannot separate their effects or infer general model rankings. The owner was asked to share. The services and grants were lab fixtures. This measures frontend adoption and maintenance with available services. It leaves spontaneous sharing, visual quality, cross-model handoffs and production service authorization open.

## Repeating the exercise

Use the browser extra with Nontainer 0.28.0 or newer and a sibling Studio checkout with its offline assets. The live command incurs provider charges. Use a fresh directory. The grader alone uses saved trees and no model API.

```sh
uv sync --locked --extra browser
uv run --locked --extra browser playwright install chromium
uv run --locked --extra browser python -m agex_lab.browser_trial runs/grid-new --target 2.35 --live
uv run --locked --extra browser python -m agex_lab.browser_grade runs/grid-new
```

The original runs used Nontainer `2de422a` then `409e62a` with Studio assets at `78ce013`. The spending targets were $4.00 and $2.35. Per-turn limits were unchanged. The final offline replay used Nontainer `b203f56` and Studio `e358623` with the TSX loader. Local run folders hold manifests, prompts, traces, workspaces and replay results. The historical results remain in `replay.json`, with the final recheck saved separately in `final.json`.
