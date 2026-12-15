# A persistent world for curation experiments

Can a new session build on earlier work with less help from the user? Can a
returning session keep up with changes elsewhere? The useful unit of evaluation
is a reader doing real work. A beautifully written memory can be redundant or
lead a reader astray.

## What should stay fixed

Build a same-user rental business once, then reuse it across experiments.
Preserve source commits, complete traces, simulated records, project descriptions
and the set of visible sessions at each point in time. A reader should see what
it could have known at that point, including mistakes, retired work and projects
that have never published anything. Keep private controls synthetic.

Each snapshot needs an independent answer key. Store the current business rule,
source owner, authoritative record, service availability and expected response
when data is missing. Keep that key outside every agent's workspace. Check
actions as well as answers. A coincidentally correct count from last week's
report is weak evidence of a successful inventory check.

The [Round 28 fixture](../src/agex_lab/round28_world.py) starts with ten sessions.
It freezes commits within an experiment, so the expensive metadata, reviews
and source work can be reused across readers. New builds produce new IDs.
An eventual fixture archive should include the revision graph and answer keys,
the SDK revisions needed to read them and a checksum. A benchmark run should
copy the archive and leave the source untouched.

## What should vary

Start with a normal hidden session, a scheduled check, ordinary terminal tools
and watched files in Commons. A host chooses which sessions participate and
which subscriptions new readers start with. Readers can remove a watch.
Keep the following decisions in the curator workspace or its seed configuration
as the primitives settle.

| Decision | Possible recipes |
| --- | --- |
| What deserves attention? | Explicit preferences, common obstacles, duplicative code, obsolete interfaces |
| What is delivered? | Working notes, a short directory, pointers to topic files, changes since the previous review |
| Who maintains it? | One generalist, separate curators with distinct subscriptions, the project owners themselves |
| When is a review useful? | Periodic activity checks, end of a milestone, a batch of changed sessions |
| How much authority? | Record observations, suggest a joint effort, send a non-waking question to an owner |

The first comparison changes only [instructions](../experiments/round28.toml)
between two watched conditions. Longer term, let recipes supply the schedule,
scripts and initial file tree. Changes to the host should be motivated by a
capability useful outside curation. Keep a baseline without a curator in every
round.

## Increase difficulty deliberately

1. **Small, about ten sessions.** Establish whether a reader can find unshared
   work, distinguish a project from a service and adapt to a corrected rule.
2. **Medium, about twenty.** Add plausible competing ledgers, superseded
   services, user forks, versioned clients, and workflows spanning several days.
   Vary how recently descriptions refreshed. Include tasks with no useful match.
3. **Large, about a hundred.** Introduce cold projects, unrelated conversations,
   long histories and changes that arrive faster than a curator can review them.
   Measure work per changed source and whether irrelevant material crowds out
   useful context.

Use scripted changes for repeatable controls and retain a separate set of
naturally generated projects for validation. Keep some tasks unseen during
recipe tuning. Repeat the curator as well as the readers before generalizing
a result beyond a single generated note.

## Count the whole cost

Compare exact outcomes, unnecessary work, stale claims, unsupported actions,
tool errors and missed opportunities. Separate the cost of creating the world
from the recurring costs of maintaining descriptions, curating notes and
delivering them to every reader. Report the number of readers sharing those
costs. Record both the initial preview and subsequent diffs. Inspect what the
reader actually received, especially when a long update gets clipped.

A cheap reader plus an expensive curator might pay off in a busy workspace.
For a quiet one, a good session directory alone may be enough.
