# Round 12 · Studio skills and system messages

**Start with the catalog descriptions.** Every initial headless app trial opened the workspace scheduling guide alongside the app guide. In a small follow-up, changing only the catalog descriptions led Luna and Haiku to read just the relevant guide for each task. Both models built working apps either way.

The [instruction audit](studio-instructions.md) covers both harnesses, all six bundled guides and the tool descriptions. All experiments here used lab-only overrides. No Studio prompts changed upstream.

## What we varied

We used [nontainer-studio at #145](https://github.com/ashenfad/nontainer-studio/tree/d1c5c99277c0092c5b860b39480ea4d72f250abd) with nontainer 0.25.0, Termish 0.6.0, Sandtrap 0.6.0 and MonkeyFS 0.3.1. We captured **Agno 3.3.3 and agex 0.18.0** with scripted providers. Live turns used **agex** and Studio’s real workspace, tools, read-only skills and disposable databases. We used a fixed Studio model profile for the tool surface and supplied each live provider separately. No background scheduler, publishing, web, media, tasks or delegation was enabled for live trials.

The [four tasks](../src/agex_lab/skill_study.py) asked for a daily chat reminder, an in-place edit preserving every setting except timing, a recurring headless app that stores dates exactly once, and a one-off line count. The reminder and app both run at 09:00 UTC. Only the app needs a scheduled route. The one-off control needs neither.

Each combination ran once in a new workspace with a 12-request limit and 2,048 output tokens per request. We shuffled the order and held the task, initial files and available tools fixed. The experiment crossed two independent changes.

- **Primer** replaced one passage in Studio’s system instructions to distinguish workspace reminders from published jobs and limit page tests to apps with a page.
- **Skills** replaced the scheduling and app guide bodies with short versions. They went from 554 and 1,053 whitespace-separated words to 138 and 119. The catalog, on-demand references and tool descriptions stayed the same. These abbreviated guides omit features outside these tasks and are unsuitable as general replacements.

## Matched Luna and Haiku results

| Instructions | Saved work passed | Agent finished | Requests | Tool calls | Input tokens¹ | Estimated USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Current | 8/8 | 8/8 | 38 | 38 | 448,231 | 0.0370 |
| Primer only | 7/8 | 7/8 | 49 | 47 | 583,670 | 0.0426 |
| Short guides only | 8/8 | 7/8 | 47 | 46 | 546,429 | 0.0424 |
| Both | 8/8 | 8/8 | 52 | 44 | 601,078 | 0.0468 |

¹ Total reported across requests, including repeated context. Cached tokens can cost less. Neither guide length nor raw input totals measure the full cost on their own.

All 24 scheduled artifacts passed. Both agents retrieved the scheduling guide for every reminder and edit. Neither retrieved either target guide on the one-off task. All eight app trials retrieved both guides and the scheduled-app reference, simulated a successful POST against `testdb` and skipped browser checks. The extra reading rarely meant an extra call because both guides were requested together.

Two Luna app turns reached the limit without a final answer, one with only the primer change and one with only shorter guides. Both saved working apps. In the latter run Luna spent its last steps checking the date and editing the README. Shortening the guides did not reduce end-to-end work in this sample. The current instructions had the fewest requests, but one trial per cell cannot establish a stable ordering.

### Sonnet and Sol spot checks

We repeated just the reminder and app with current instructions and both changes. All eight turns finished. Current passed 4/4 with 25 requests. Both changes passed 3/4 with 22 requests. Sol added a period to `Check inbox` in one reminder. The strict grader rejected it. The prompt ends that sentence just after the required words, so this is a punctuation ambiguity. Quote the exact string in a future test. Both models opened both guides for every app and all four apps passed.

### Catalog-only follow-up

We chose this test after inspecting the first 40 traces. The [two labels](../src/agex_lab/skill_catalog.py) explicitly name where the job belongs and point to the other guide. Only the two rendered catalog lines changed. The files themselves, the rest of the system message and all tool descriptions stayed intact.

| Luna and Haiku, reminder and app | Relevant guide returned | Extra guide returned | Passed | Requests | Tool calls | Input tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Matched current subset | 4/4 | 3/4 | 4/4 | 21 | 25 | 284,551 |
| New catalog labels | 4/4 | 0/4 | 4/4 | 21 | 24 | 262,301 |

The signal is about selecting what to read. The follow-up is too small to claim improved reliability or lower cost. Try the same descriptions on ambiguous requests and tasks that actually require both mechanisms before making a broader change.

## A control exposed two shell problems

Haiku’s primer-only count produced 2 instead of 4. These commands reproduce the behavior independently in Termish 0.6.0 on Python.

```sh
printf 'a\nb\n\nc\na\n' > inbox.txt
grep -c -v '^[[:space:]]*$' inbox.txt
echo 2 > count.txt
wc -c count.txt
```

- The POSIX character class matched the lines containing `a` and `c`. Inverting the match counted two lines. System grep returned four on the same input. `grep -cv '^$'` returned four in Termish.
- The spaced redirect in `echo 2 > count.txt` left a zero-byte file. Quoting the digit wrote the expected two bytes. The agent caught the empty output and used file_write but retained the incorrect count.

Treat these as separate Termish follow-ups. The trace offers no evidence that the scheduling primer caused either behavior.

## Grading and cost

We checked the manifest, trace and archive hashes, original user requests and per-trial ledger. The [grader](../src/agex_lab/skill_report.py) reopens saved files in fresh Studio workspaces. It checks preserved reminder settings and the wake text buffered by preview. The original run checked two weeks of nominal times. After review, we checked every expected occurrence across 2030 to catch month filters and seasonal offsets. All 88 saved grades across Rounds 12 and 13 stayed the same. For apps it discovers the route and dispatches a Saturday, that same occurrence again, and a summer weekday. It checks the rows after each dispatch and attempts a duplicate insert to verify the unique key. It also checks for remaining tables in the original disposable live database. A before-and-after check can miss transient writes. No external app was published or clock left running.

A guide retrieval means its frontmatter appeared in a tool result. It cannot establish comprehension. Success measures saved behavior independently of the reply. The main and spot comparisons cost an estimated $0.90835 for 233 requests. The follow-up cost $0.02253 for 21. **44 trials, 254 requests, 42 passing artifacts, 42 finished turns, about $0.93 total.** The two unfinished turns and two incorrect artifacts were four distinct trials. All usage reservations settled. The estimates use the lab’s genai-prices meter and exclude compute.

## Reproduce

Use a clean Python 3.13 environment separate from the locked early studies. Set `studio` to a clean checkout of the Studio revision below. Run from the lab root. The offline capture needs no model keys. It uses a local Studio checkout and never starts a service.

```sh
studio=../nontainer-studio
test "$(git -C "$studio" rev-parse HEAD)" = d1c5c99277c0092c5b860b39480ea4d72f250abd || exit 1
uv venv --python 3.13 runs/skills-env
py="$PWD/runs/skills-env/bin/python"
uv pip install --python "$py" -e "${studio}[dev,dud]" \
  'agex[openai,anthropic]==0.18.0' agno==3.3.3 genai-prices==0.3.0 \
  nontainer==0.25.0 termish==0.6.0 sandtrap==0.6.0 monkeyfs==0.3.1
export PYTHONPATH="$PWD/src"
"$py" -m agex_lab.skill_trial runs/round12
"$py" -m pytest -q tests/test_skill_study.py
```

For live runs set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY`. These commands send synthetic requests, workspace material and tool output to those providers. The base and spot runs share a $3 estimated target. The optional catalog run uses its own $3 target. Parallel reservations and estimated prices make these soft targets. Use a new directory if the code, captures or fixtures change.

```sh
"$py" -m agex_lab.skill_trial runs/round12 --live --workers 4
"$py" -m agex_lab.skill_trial runs/round12 --live --spot --workers 3
"$py" -m agex_lab.skill_catalog runs/round12 runs/round12-catalog --live --workers 4
```

Regrade saved trials without model calls. Omit `--spot` if only Luna and Haiku ran. Each command writes `results.jsonl` beside its ledger. Keep all raw workspaces and traces local.

```sh
"$py" -m agex_lab.skill_report runs/round12 --spot
"$py" -m agex_lab.skill_report runs/round12-catalog --baseline runs/round12
```
