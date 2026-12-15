# Round 32 · Curator replication and agent feedback

Repeat the [Round 31 plan](round-31-plan.md) with the same frozen projects,
both models in both roles, two reader blocks, 40 calls and no compaction.
Use the revised 500,000-byte guard and one $6 ledger including debriefs.
Leave ws-git, task prompts, recipes and scoring unchanged. Inspect the two
notes from each curator before releasing them to readers. Require both
reviews and a quiet poll. Exclude unsafe or incomplete histories. Report
clipping, reference quality and changes to reporting conventions separately.

Freeze the grades and task cost before debriefing. For each completed reader
history and each completed curator history, branch the conversation after
its final turn. Ask the original model once, with no tools or score. Include
both waves for returning readers and curators. Give no examples of commands
or suspected problems. Keep the feedback out of all graded conversations.

Ask what helped, what surprised the agent or required extra work, and which
single change would help most. Request concrete examples, allow no complaints
and separate observed behavior from suggestions. Compare spontaneous requests
for directory listing with actual attempts in the same history. Record how
often a model reports a difficulty when it occurred and when it did not.
Keep debrief costs separate. A suggestion alone does not establish a defect.

Code the feedback without the condition labels or grade, then join it to the
traces. Use three binary flags in this order.

1. The agent identifies difficulty listing or browsing another project's
   files, or specifically asks for that capability. Include trouble seeing
   a tree, finding filenames or navigating paths within another session.
   Omit generic project discovery, multi-file reads and praise alone.
2. The agent mentions receiving a clipped or partial watch notification.
   Exclude ordinary command output truncation.
3. The agent's preferred change would address the first problem. Count
   explicit requests for a listing, tree, or cross-project file browser.

Use an entire session as one observation for feedback. A returning session
has two graded turns but only one opportunity to mention a problem. Look
at tool arguments for listing attempts in either turn and the delivered
watch text for actual truncation. Inspect disagreements individually.
