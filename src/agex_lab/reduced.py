"""Sessions with only the tools the reduced recipes keep.

Files, `ws-git`, `ws-sessions directory` and `send`, delegates, schedules, apps
and disposable test runs. There is no Commons mount, library installer, service
binding, watch or Forge. A recipe that needs more than this needs more than text.
"""

from contextlib import closing, contextmanager

from agex import Agent
from agex.record import dump_run
from nontainer import EnvironmentRunner
from nontainer.adapters.tools import Toolset
from nontainer.adapters.wssessions import SessionPeer
from nontainer.apps import enable_apps, skill_mounts
from nontainer.wsgit import register_wsgit

from .benchmark import ROOT
from .native_workplace import APP
from .worlds.rental.world import TextBrowser

REMOVED = ("ws-commons", "ws-lib", "ws-service", "ws-watch", "ws-gh")


@contextmanager
def session(
    store,
    sid,
    directory,
    *,
    root=ROOT,
    python=None,
    project=None,
    jobs=None,
    mounts=(),
    wake=None,
):
    """Yield a workspace, its app and its tools. `directory` maps each session
    to its title. Sessions can read each other only with the same `root`.
    `project` says how a disposable run may open another one.
    `jobs` makes the delegates' manager from the workspace.
    `wake` may start a turn in an idle session that was sent a note."""
    settings = {} if python is None else {"python": python}
    mounts = dict(mounts) | (skill_mounts(APP, root=root) if python else {})
    with store.open(sid, root=root, mounts=mounts, **settings) as ws:
        register_wsgit(ws)
        app = enable_apps(ws, APP) if python else None
        if project:
            EnvironmentRunner(project, configure=enable_apps).register(ws)
        if kept := [name for name in REMOVED if name in ws.runtime.commands]:
            raise ValueError(f"Expected none of {kept}")
        with closing(jobs(ws)) if jobs else contextmanager(lambda: (yield))() as made:
            tools = Toolset(
                ws,
                apps=TextBrowser(app) if app else None,
                sessions=made,
                sessions_interface="terminal",
                session_directory=lambda: [
                    SessionPeer(name, title=title) for name, title in directory.items()
                ],
                send_to=[name for name in directory if name != sid],
                wake_peer=wake,
                vision=False,
                schedules=False,
            )
            yield ws, app, tools


def turn(ws, tools, provider, prompt, primer="", jobs=None):
    """Play one turn. Return what opened it, and each tool's `(text, failed)`."""
    with closing(
        Agent(provider, primer=primer).session(ws, toolset=tools, sessions=jobs)
    ) as chat:
        outcome = chat.say(prompt)
        trace = dump_run(chat.runs[-1])
    if outcome.status != "completed":
        raise RuntimeError(outcome.message or outcome.status)
    parts = [(m["role"], p) for m in trace["messages"] for p in m["parts"]]
    opening = "\n".join(
        p["text"] for role, p in parts if role == "user" and p["kind"] == "text"
    )
    results = [
        (str(p["content"]), bool(p["is_error"]))
        for _, p in parts
        if p["kind"] == "tool_result"
    ]
    return opening, results
