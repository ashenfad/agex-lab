# Which instructions reach a Studio agent?

[Round 12](skills-and-primers.md) compared what a new session is told with what its tools can do. The most useful change is small. Tell agents **where the job should live** in the skill catalog. Keep the exact command and verification procedure in the relevant guide.

## What a fresh session receives

We captured Studio’s instructions after assembly, including nontainer’s workspace guidance and the catalog generated from each mounted skill’s frontmatter. For Agno we recorded what the scripted model received. For agex we recorded the session’s system message and registered tool descriptions. The counts below are characters, excluding tool parameter schemas, history, provider formatting and the skill bodies that agents can read on demand.

| Local configuration | System | Six tool descriptions | Mounted guides |
| --- | ---: | ---: | ---: |
| agex, solo | 4,598 | 19,450 | 4 |
| Agno, solo | 4,689 | 19,450 | 4 |
| agex, delegation and tasks | 6,238 | 19,663 | 6 |
| Agno, delegation | 6,127 | 19,640 | 5 |

Both solo configurations deliberately disable delegation, agex tasks, web and media. Both team configurations enable terminal delegation and leave scheduled delegation off. Only the agex team has agent-defined tasks. These are controlled configurations. They do not estimate the size of a typical customer session.

In the solo pair Agno adds a Markdown formatting instruction. Five tool descriptions match exactly. The Python description orders the same sections differently. The agex terminal description alone is 10,429 characters. Together with `run_python` it accounts for 15,944 of the 19,450 characters in the tool descriptions. Trimming an on-demand guide saves nothing before the agent requests it.

## Recommended edits, in order

1. **Distinguish the two kinds of schedule in the catalog.** All 12 initial headless trials read both guides in the first terminal call. Both small models selected only the app guide when we changed just the two catalog lines. The [exact labels](../src/agex_lab/skill_catalog.py) include the scope, command names and a pointer to the other guide. This is a small exploratory result. The study cannot tell which part of the label helped.
2. **Make the browser check conditional wherever it appears.** The [Studio primer](https://github.com/ashenfad/nontainer-studio/blob/d1c5c99277c0092c5b860b39480ea4d72f250abd/nontainer_studio/prompts.py) directs scheduled jobs in general to app simulation. The [terminal description](https://github.com/ashenfad/nontainer/blob/v0.25.0/nontainer/adapters/render.py) requires `test_app` after every app change. The app guide exempts headless jobs. Use one rule across the three layers. For a page, verify the data and interaction with `test_app`. For a scheduled route, simulate the due time against `testdb` and inspect the resulting rows. An app with both needs both checks. No headless trial called `test_app`, so this is a consistency fix.
3. **Keep instructions about consequences agents can act on.** The Studio primer describes the human editing an earlier message. The toolkit describes automatic commits per mutating call. There are different boundaries here. Agents need to know that workspace files are versioned, only `app/` publishes, and `db` is shared across versions. Put the live-data warning and test binding beside the database API. Leave the editor interaction to the human-facing docs.
4. **Give sequencing advice one precise meaning.** The system message, terminal and Python descriptions each say one call per turn. Agents routinely use several model steps in one conversation turn. Say “Within one model reply, batch shell work into one terminal call. Wait for its result before running dependent code.” Retain the exception for independent writes to different files. Test this with dependent file edits before deleting existing guidance.
5. **Test the cost of app instructions on ordinary tasks.** The terminal includes handler, browser, vendor and testing guidance even for a line count. Try moving the long examples behind the app guide when it is mounted. Preserve a usable fallback for embedders without Studio skills. The live comparison changed the routing paragraph and skill bodies. It did not test removing tool description text.

## Checks by skill

| Guide | What to preserve or change |
| --- | --- |
| [scheduling](https://github.com/ashenfad/nontainer/blob/v0.25.0/nontainer/skills/scheduling/SKILL.md) | Preserve the in-place edit example, preview side effects, write defaults and scheduled pipeline failure rule. The scheduled delegation section is conditional in prose even in a session without delegation. Consider indicating availability in the catalog or the command help. Keep the SDK wording independent of Studio. |
| [building-apps](https://github.com/ashenfad/nontainer-studio/blob/d1c5c99277c0092c5b860b39480ea4d72f250abd/skills/building-apps/SKILL.md) | Keep the scheduled app reference and its examples. Every initial app run retrieved it. Lead with the applicable checks for a page, handler or headless job. Test whether a mandatory README and a waiver for each empty test tier are helpful on small drafts. |
| [starting-from-published](https://github.com/ashenfad/nontainer-studio/blob/d1c5c99277c0092c5b860b39480ea4d72f250abd/skills/starting-from-published/SKILL.md) | The skill appears only with the relevant discovery and delegation features in these captures. The terminal example uses `--inherit full` while the explanation reverts to `inherit="full"`. Render the explanation in the same syntax. Preserve the warning that a full origin tag includes uploads and notes. |
| [agent-tasks](https://github.com/ashenfad/nontainer-studio/blob/d1c5c99277c0092c5b860b39480ea4d72f250abd/skills/agent-tasks/SKILL.md) | The agex task skill appears with its host grants. Keep typed examples, `objects=()` for untrusted input and stand-ins. Make the final real-model check conditional on permission to incur the cost. |
| [making-videos](https://github.com/ashenfad/nontainer-studio/blob/d1c5c99277c0092c5b860b39480ea4d72f250abd/skills/making-videos/SKILL.md) | The main narration section checks for media. The long-video delegation recipe specifically directs helpers to use `media.speech` even in the captured team sessions without that grant. Offer a silent scene with an explicit duration when speech is unavailable. |
| [nontainer-ecosystem](https://github.com/ashenfad/nontainer-studio/blob/d1c5c99277c0092c5b860b39480ea4d72f250abd/skills/nontainer-ecosystem/SKILL.md) | Keep architecture explanations here for questions about the stack. The generated READMEs already identify installed versions. Avoid copying their implementation detail into operational guidance. |

The non-scheduling findings are a reading of the rendered instructions. We did not run voice calls, publish apps, call helpers or generate media. A useful regression check would render a session with a capability turned off and verify that every remaining recipe has a usable path.
