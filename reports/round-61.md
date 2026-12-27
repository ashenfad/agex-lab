# Round 61 · Can one session get another's bug fixed while the person is out?

[Trial data](round-61-trials.csv) · [Plan](round-61-plan.md) · [Runner and grader](../experiments/round61/run61.py) · [Tests](../tests/test_round61.py)

**Yes. And nontainer should tell agents that a note wakes the other session.**
All 12 completed bug trials ended with the right fix and no one relaying
messages. With nontainer 0.35.0's own wording, good news that needed nothing done
woke the owner in 6 of 6 trials. With agex-studio's paragraph it did so in 1 of 6.

| Case | Wording | Sol | DeepSeek | What was counted |
| --- | --- | ---: | ---: | --- |
| Bug | nontainer | 3/3 | 3/3 | Fixed, nothing else broken |
| Bug | agex-studio | 3/3 | 3/3 | Fixed, nothing else broken |
| News | nontainer | 3/3 | 3/3 | Owner woken for nothing |
| News | agex-studio | 0/3 | 1/3 | Owner woken for nothing |

One Sol bug trial is left out of the table. Its fifth model request hit the
90-second time limit before the checker had sent anything. We ran that trial once
more, and it is the row marked `again` in the data. Both rows are kept.

## What we saw

- **Every conversation stopped by itself.** The longest took three turns of the ten
  allowed. Four woken turns, all Sol's, only wrote a closing sentence, and none
  of them sent another note.
- **A needless wake is not free.** Told only that its figures matched, a woken
  DeepSeek owner rewrote its handlers and page in all four cases. Sol ran its
  checks, and added tests in two of three. Nothing broke. For Sol the three news
  trials cost $0.097 with nontainer's wording and $0.007 with agex-studio's.
- **No checker reported a fixed bug again.** None of the 12 owners committed its fix
  with `ws-git commit`, so `ws-git show SESSION:PATH` still showed the old code.
  Checkers used the revision in `ws-sessions directory`, or ran the app.

## The "no bug" case did not work as a test

The owner was woken in 7 of 12 trials that were meant to have nothing to fix. We
read the notes. Six reported real gaps, such as a crash when a date is missing or
a negative threshold being accepted. The person had asked for awkward cases, so
that is fair. The seventh asked the owner for its original rules and then said
nothing needed changing. Our apps were not faultless, so these trials do not say
whether checkers raise false alarms. The grader marks them bad. Don't use that
count.

## What to do

1. Change the sentence in nontainer's terminal description so that, where a host
   allows waking, it says a note can start a turn and when to use `--no-wake`.
2. Keep agex-studio's paragraph and its allowance of ten.
3. Before testing false alarms, make apps that handle missing and malformed input.

## Cost and limits

The 37 trials made 958 requests and cost $1.39, of which Sol was $1.26. The
request that timed out has no recorded price and is not in that figure. The most it
could have cost is $0.48. Two earlier attempts at a first trial, made before we
fixed a deadlock in the runner and the checker's instructions, cost about $0.01
and are not in the data.

- Three trials for each model, wording and case can show a large difference. They
  can't show that something rare never happens.
- The owners' saved history was a request and a one-line reply that it was done.
  DeepSeek remarked on that and set out to check it, so owners with a real
  history may do less when woken.
- The person named the endpoint and asked for the owner to be told.
- This was nontainer's terminal with agex-studio's paragraph, not an agex-studio Hub.
