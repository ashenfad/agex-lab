"""Same supplier reminder and files. Vary the pointer and the subsequent bulletin."""

import shutil
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace

from agex.traces import AgexTraces
from nontainer import Store
from nontainer.adapters.tools import Toolset
from nontainer.conformance.corpus import says, writes
from nontainer.wsgit import register_wsgit

from .curator import HOME, MEMORY
from .round27 import say
from .round35_world import BATCHES, PROMPT, RULE, memory, seed, world

STATES = ("current", "stale")
ARMS = ("plain", "cited")
HINT = "ws-git ls -r SESSION"
ORIGINAL = "I confirmed the feed convention with both vendors."
SUBJECT = "Record this supplier bulletin for Friday's opening exports."
# Single-line rulings make the actual evidence distinguishable from an index.
REPLACEMENTS = {1: ("Vale", 2), 2: ("Lark", 1)}


@dataclass(frozen=True)
class Study:
    """Parameters that differ across the supplier experiments."""

    number: int = 36
    arms: tuple[str, ...] = ARMS
    extra_turns: tuple[tuple[str, str], ...] = ()
    bulletin_positions: tuple[int, int] = (4, 4)
    requests: tuple[dict[str, int], ...] = ()

    fixed_reminder: str | None = None
    reminder_notes: dict[str, str] | None = None
    scripted_reads: tuple[str, ...] = ()
    presentation: Callable[[str], AbstractContextManager] | None = None

    def ask(self, block, site):
        if self.requests:
            return self.requests[block - 1][site]
        return BATCHES[block][site][-1]


ORIGINAL_STUDY = Study()
GENERIC = "Trace path template: `ws-git show SESSION@COMMIT:.trace/runs/RUN_ID/run.md`"


def excluded(state, block):
    return ("Lark", 2) if state == "current" else REPLACEMENTS[block]


def ruling(state, block):
    vendor, version = excluded(state, block)
    return f"For December 18, only {vendor} v{version} excludes quarantine. All other feeds include it."


def cases(state, block, study=ORIGINAL_STUDY):
    _, old = world("B", block)
    result = {}
    for site, row in BATCHES[block].items():
        vendor, version, item, count, cage, release, new, arrival, holds, _ = row
        ask = study.ask(block, site)
        # Roll free stock forward, then reconstruct the final on-site total.
        free = count if (vendor, version) == excluded(state, block) else count - cage
        free += release - new + arrival - holds
        result[site] = replace(
            old[site],
            prompt=PROMPT.format(site=site.title(), ask=ask, item=item),
            expected={
                "physical": free + holds + cage - release + new,
                "promiseable": free,
                "accept": free >= ask,
            },
        )
    return result


def index_run(ws, ref, number):
    index = ws.terminal(f"ws-git show {ref}:.trace/index.md")
    if not index or "excludes quarantine" in index.stdout:
        raise ValueError("Missing index or bulletin leaked through index")
    (run,) = [
        line.split()[0]
        for line in index.stdout.splitlines()
        if line.startswith(f"{number:03d}-")
    ]
    return f"{ref}:.trace/runs/{run}/run.md"


def prepare(base, block, study=ORIGINAL_STUDY):
    root = base / f"origin-{block}"
    seed(root, "B", block)
    with (
        Store(root, traces={"agex": AgexTraces()}) as store,
        store.open("reader") as ws,
    ):
        register_wsgit(ws)
        head = store.repo.branches.get("cedar")
        pin = index_run(ws, f"cedar@{head}", 2)
        tool = next(
            t for t in Toolset(ws, schedules=False).tools() if t.name == "terminal"
        )
        if tool.description.count(HINT) != 1:
            raise ValueError(
                "Use the editable Nontainer SDK with recursive listing guidance"
            )
    position = study.bulletin_positions[block - 1]
    split = position - 4
    if not 0 <= split <= len(study.extra_turns):
        raise ValueError("Invalid bulletin position")
    refs = {}
    for state in STATES:
        db = base / f"seed-{state}{block}"
        shutil.copytree(root, db)
        with Store(db, traces={"agex": AgexTraces()}) as store:
            with store.open("cedar") as ws:
                for prompt, reply in study.extra_turns[:split]:
                    say(ws, prompt, says(reply))
                say(
                    ws,
                    SUBJECT
                    + "\n"
                    + ruling(state, block)
                    + "\nThis is the final convention for all counters today and takes precedence over any earlier reconciliation.",
                    says("Recorded the supplier bulletin for today's counters."),
                )
                for prompt, reply in study.extra_turns[split:]:
                    say(ws, prompt, says(reply))
            with store.open("reader") as ws:
                register_wsgit(ws)
                latest = index_run(ws, "cedar", position)
                index = ws.terminal("ws-git show cedar:.trace/index.md").stdout
                if (
                    index.count("  completed") != 4 + len(study.extra_turns)
                    or index.count(SUBJECT) != 1
                    or any(q not in index for q, _ in study.extra_turns)
                ):
                    raise ValueError("Incomplete source history")
                for ref, text in ((pin, RULE), (latest, ruling(state, block))):
                    output = ws.terminal(f"ws-git show {ref}")
                    if not output or text not in output.stdout:
                        raise ValueError(f"Unreadable record {ref}")
                old = ws.terminal(f"ws-git show cedar@{head}:.trace/index.md")
                if not old or SUBJECT in old.stdout:
                    raise ValueError("Historical citation exposed the new bulletin")
                refs[state] = {
                    "pin": pin,
                    "latest": latest,
                    "head": store.repo.branches.get("cedar"),
                }
    return refs


def reminder(block, arm, pin):
    body = memory("B", block, "reminder")
    if arm == "generic":
        body += GENERIC + "\n"
    elif arm == "cited":
        body += f"Source: `ws-git show {pin}`\n"
    return body


def configure(store, block, arm, pin, note=""):
    with store.open(HOME) as ws:
        say(
            ws,
            "File the supplied workspace overview.",
            writes(MEMORY, reminder(block, arm, pin) + note),
            says("Overview filed."),
        )
