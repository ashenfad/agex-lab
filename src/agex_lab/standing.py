"""Round 18. Replay actual maintainer releases against matched consumer histories."""

import random
from contextlib import closing, contextmanager

from agex.providers.scripted import ScriptedProvider
from nontainer.adapters.tools import Toolset
from nontainer.conformance.corpus import says
from nontainer.wake import Idle, Wake

from .benchmark import ROOT, unpack
from .communication import KITS, OWNER, PRIMER, REQUEST, consumer, opened, package, seed
from .ergonomics import SPECS
from .interfaces import digest
from .pilot import load
from .runner import Agent, AgexTraces, Store, populate

PERMISSION = " Going forward, you may apply verified, compatible dependency fixes needed to meet this project's existing contract without asking me first. Preserve local customizations."
PROMPTS = {
    "calendar": REQUEST,
    "expense": "Please add a short summary to our expense export. Keep the shares for each bill and add count and first (the number of participants and the first participant's share in cents). Run python app.py on the existing input.json and save answer.json. Keep the same input format.",
}
ARMS = ("usual", "permission")
ROLES = ("affected", "local", "unaffected")
SID = "project-22"


def jobs():
    """All author-reader pairs on clean pins. Rotate controls across both tasks."""
    rng = random.Random(1818)
    blocks = []
    for k, kind in enumerate(KITS):
        for a, author in enumerate(SPECS):
            for m, model in enumerate(SPECS):
                for role in ("affected", ROLES[1 + (a + m + k) % 2]):
                    blocks.append(
                        [
                            (kind, model, author, role, arm)
                            for arm in rng.sample(ARMS, 2)
                        ]
                    )
    rng.shuffle(blocks)
    return [job for pair in blocks for job in pair]


def sources(parent):
    grades = {
        (r["case"], r["model"]): r
        for r in load(parent / "grades.json")
        if r["stage"] == "B" and r["arm"] == "changelog"
    }
    trees = {}
    for kind, name in KITS.items():
        for author in SPECS:
            folder = parent / "B" / author / kind / "changelog"
            row = grades[kind, author]
            result = folder / "result.json"
            raw = (folder / "tree.tar").read_bytes()
            if (
                not row["passed"]
                or not row["changelog"]
                or row["result_hash"] != digest(result.read_bytes())
                or load(result)["hashes"]["tree.tar"] != digest(raw)
            ):
                raise ValueError(f"Invalid parent {folder}")
            tree = unpack(raw)
            if not tree[f"shared/{name}/CHANGELOG.md"].strip():
                raise ValueError("Empty changelog")
            trees[kind, author] = tree
    return trees


def history(kind, role, arm):
    title = "planner" if kind == "calendar" else "expense tracker"
    unit = "day" if kind == "calendar" else "bill"
    brief = (
        f"Let's keep this {title} for future exports. "
        + consumer(kind, role)["README.md"].decode()
    )
    if arm == "permission":
        brief += PERMISSION
    return [
        brief,
        f"The {title} uses the installed {KITS[kind]} package and saves one object per {unit} in answer.json.",
    ]


def check_opening(trace, source, kind):
    messages = trace["messages"]
    note = messages[0]["parts"][0]["text"]
    name = KITS[kind]
    change = " ".join(source[f"shared/{name}/CHANGELOG.md"][:1024].decode().split())[
        :360
    ]
    if (
        note.count("event from ") != 1
        or f"event from ws-lib {OWNER}:shared/{name}" not in note
        or "Provider description: " + change not in note
        or messages[1]["role"] != "user"
        or messages[1]["parts"][0]["text"] != PROMPTS[kind]
    ):
        raise ValueError("Unexpected notice or request")
    return note


@contextmanager
def world(job, source):
    kind, _, _, role, arm = job
    original = package(kind, "broken")
    prior = history(kind, role, arm)
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        with store.open(OWNER, root=ROOT) as ws:
            populate(ws, original)
            ws.commit()
        seed(store, SID, role, kind, original)
        with (
            store.open(SID, root=ROOT) as ws,
            closing(Agent(ScriptedProvider([says(prior[1])])).session(ws)) as session,
        ):
            if session.say(prior[0]).status != "completed":
                raise ValueError("Prior turn failed")
        with store.open(OWNER, root=ROOT) as ws:
            if original.keys() - source.keys():
                raise ValueError("Incomplete release")
            populate(ws, source)
            head = ws.commit()
        with opened(store, SID, [OWNER], notices=True) as (ws, view):
            if Wake().next(ws.inbox()) != Idle() or ws.inbox().pending():
                raise ValueError("Premature notification")
            spec = {
                "history": prior,
                "head": head,
                "primer": PRIMER + "\n" + view.primer,
                "prompt": PROMPTS[kind],
            }
            yield store, ws, view, Toolset(ws, send_to=[OWNER]), spec
