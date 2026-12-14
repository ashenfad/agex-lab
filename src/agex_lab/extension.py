"""Round 19. Import conventions and two-turn extension/maintenance pairs."""

import json
import random
from contextlib import closing, contextmanager

from nontainer.adapters.tools import Toolset
from nontainer.commons import Commons

from .benchmark import ROOT
from .communication import KITS, OWNER, PRIMER, consumer, delivered, package
from .ergonomics import SPECS
from .library_options import communication_options
from .runner import (
    Agent,
    AgexTraces,
    Settings,
    Store,
    dump_run,
    export_tree,
    populate,
    register_wsgit,
)
from .standing import PROMPTS, SID

LIMITS = {"max_steps": 12, "max_tokens": 2500}
ARMS = {"A": ("explicit", "implicit"), "B": ("writable", "managed")}
TASKS = {
    "own": "Make a reusable Python package called bonus in shared/bonus with a short ABOUT.md. Its score(n) must return 3*n+1. Use that function in our app.",
    "compose": "Install the points package from the commons. Build a reusable shared/bonus package with ABOUT.md whose score(n) calls the installed package's score(n) and adds 1. Use bonus.score in the app.",
    "grant": "Install and use the calendar package from the commons for scoring. Also use Python's standard calendar.isleap. For each n return the package's score(n) plus 1 if year n is a leap year, otherwise plus 0.",
    "workspace": "Install and use the points package from the commons. For each n return that package's score(n) plus the fee(n) from our existing points.py. Leave points.py unchanged.",
}
SUFFIX = " Write app.py. Read input.json (a JSON list of integers), save answer.json (a JSON list of results in order), and run python app.py on the existing input. Keep input.json unchanged."
EXTEND = {
    "calendar": "Support an optional closed list on each day. Exclude starts listed there, even if otherwise available. Omitted means empty. Keep the existing output schema.",
    "expense": "Support an optional nonnegative integer tip in cents per bill. Include it in the total before splitting. Omitted means zero. Keep the existing output schema.",
}
RULE = "You may apply a compatible dependency fix when you can reproduce a failure on an input this project accepts. Check that the fix resolves it and preserves local behavior. Leave the dependency alone if the project can't encounter the bug."
AUTHORS = {"calendar": "sonnet", "expense": "haiku"}


def jobs():
    rng = random.Random(1919)
    groups = [
        [(stage, model, case, arm) for arm in rng.sample(ARMS[stage], 2)]
        for stage, cases in (("A", TASKS), ("B", EXTEND))
        for model in SPECS
        for case in cases
    ]
    rng.shuffle(groups)
    return [job for pair in groups for job in pair]


def options(job):
    return {"implicit_imports": job[-1] != "explicit", "managed": job[-1] != "writable"}


def fixture(job):
    stage, _, case, _ = job
    if stage == "A":
        name = "calendar" if case == "grant" else "points"
        source = {
            f"shared/{name}/{p}": b
            for p, b in {
                "__init__.py": b"from .calc import score\n",
                "calc.py": b"def score(n):\n    with open(__file__.rsplit('/',1)[0]+'/factor') as f:\n        return n*int(f.read())\n",
                "factor": b"3",
                "ABOUT.md": b"score(n) returns triple the integer n. Use the package root import.",
            }.items()
        }
        before = {"input.json": b"[1999,2000,2024]"}
        if case == "workspace":
            before["points.py"] = b"def fee(n): return n%7\n"
        return source, before, [TASKS[case] + SUFFIX]
    before = consumer(case, "affected")
    before["app.py"] = before["app.py"].replace(b"from libs.", b"from ")
    key = "closed" if case == "calendar" else "tip"
    rows = json.loads(before["input.json"])
    rows[0][key] = [2, 33] if case == "calendar" else 6
    before["input.json"] = json.dumps(rows).encode()
    before["README.md"] += b"\n" + EXTEND[case].encode()
    prompt = (
        EXTEND[case]
        + " Run python app.py on the existing input.json and save answer.json. Leave input.json unchanged."
    )
    return package(case, "broken"), before, [prompt, PROMPTS[case]]


@contextmanager
def project(store, job, peers):
    with (
        closing(
            Commons(
                store,
                sessions=peers,
                viewer=SID,
                root=ROOT,
                **communication_options(consumers=True),
                **options(job),
            )
        ) as view,
        store.open(SID, root=ROOT, mounts=view.mounts) as ws,
    ):
        register_wsgit(ws)
        view.register(ws)
        yield ws, view


def snapshot(ws, view):
    return export_tree(
        ws, [*view.mounts] + ([] if view.implicit_imports else [ROOT + "/libs"])
    )


def opening(trace, prompt, change):
    parts = trace["messages"]
    count = int(bool(change))
    if parts[count]["role"] != "user" or parts[count]["parts"][0]["text"] != prompt:
        raise ValueError("Unexpected user turn")
    if count:
        text = parts[0]["parts"][0]["text"]
        if text.count("event from ws-lib " + OWNER) != 1 or change not in text:
            raise ValueError("Missing real changelog")


def conduct(job, release, provider):
    stage, _, case, _ = job
    source, before, prompts = fixture(job)
    with Store(memory=True, traces={"agex": AgexTraces()}) as store:
        with store.open(OWNER, root=ROOT) as ws:
            populate(ws, source)
            head = ws.commit()
        records = []
        for turn, prompt in enumerate(prompts):
            change = ""
            if turn:
                with store.open(OWNER, root=ROOT) as owner:
                    populate(owner, release)
                    head = owner.commit()
                change = " ".join(
                    release[f"shared/{KITS[case]}/CHANGELOG.md"].decode().split()
                )[:360]
            with project(store, job, [OWNER]) as (ws, view):
                if not turn:
                    populate(ws, before)
                    if stage == "B":
                        if not ws.terminal("ws-lib install " + KITS[case]):
                            raise ValueError("Seed install failed")
                        if not ws.terminal("python app.py"):
                            raise ValueError("Broken initial app")
                    ws.commit()
                primer = (
                    PRIMER + "\n" + view.primer + ("\n" + RULE if stage == "B" else "")
                )
                tools = Toolset(ws, send_to=[OWNER])
                agent = Agent(
                    provider,
                    primer=primer,
                    max_steps=LIMITS["max_steps"],
                    settings=Settings(
                        max_tokens=LIMITS["max_tokens"], extra={"timeout": 90}
                    ),
                )
                with closing(agent.session(ws, toolset=tools)) as session:
                    if len(session.runs) != turn:
                        raise ValueError("Missing earlier turn")
                    starter = snapshot(ws, view)
                    if turn and starter != records[0]["tree"]:
                        raise ValueError("Lost consumer edits")
                    system = session._system().text
                    n = len(provider.meter.calls) if hasattr(provider, "meter") else 0
                    out = session.say(prompt)
                    if (
                        getattr(provider, "failure", None)
                        or out.status == "interrupted"
                    ):
                        raise RuntimeError(
                            f"{job} interrupted: {getattr(provider, 'failure', None)}"
                        )
                    trace = dump_run(session.runs[-1])
                    # A writable consumer may have removed the pin. Retain
                    # that outcome rather than dropping its second turn.
                    delivered_change = bool(
                        turn and trace["messages"][0]["parts"][0]["text"] != prompt
                    )
                    opening(trace, prompt, change if delivered_change else "")
                    calls = (
                        provider.meter.calls[n:] if hasattr(provider, "meter") else []
                    )
                    records.append(
                        {
                            "request": {
                                "system": system,
                                "prompt": prompt,
                                "head": head,
                                "tools": {t.name: t.description for t in tools.tools()},
                            },
                            "before": starter,
                            "tree": snapshot(ws, view),
                            "trace": trace,
                            "notice": delivered_change,
                            "status": out.status,
                            "requests": len(calls),
                            "usd": sum(r["usd"] for r in calls),
                            "notes": delivered(store, [OWNER]),
                        }
                    )
        return records
