"""Keep the directory and the agent's ws-git history in a single store."""

import json
import shlex
import time
from contextlib import closing, contextmanager
from dataclasses import asdict

from .benchmark import ROOT
from .discovery import revision
from .library_options import library_options, seed_files
from .runner import (
    Agent,
    AgexTraces,
    Settings,
    Store,
    ToolCall,
    dump_run,
    export_tree,
    register_wsgit,
    restore,
)


def verify(ws, view, history):
    """Resolve the advertised commit for each package through the actual CLI."""
    fs = view.mounts["/commons"].fs
    listings = {}
    for name in fs.list("/"):
        meta = json.loads(fs.read(f"/{name}/.source.json"))
        sid = meta["session"]
        prefix = meta["path"] + "/"
        source = {
            k[len(prefix) :]: v
            for k, v in history[sid][0].items()
            if k.startswith(prefix)
        }
        if not source or revision(source) != meta["revision"]:
            raise ValueError(f"Package digest mismatch for {name}")
        for path, body in source.items():
            ref = f"{sid}@{meta['commit']}:{prefix}{path}"
            result = ws.terminal("ws-git show " + shlex.quote(ref))
            if (
                not result
                or result.stdout.rstrip("\n").encode() != body.rstrip(b"\n")
                or fs.read(f"/{name}/{path}") != body
            ):
                raise ValueError(f"Unverifiable source {ref}")
        listings[name] = meta
    expected = sum(
        k.startswith("shared/") and k.endswith("/ABOUT.md")
        for sid, (t, _) in history.items()
        if sid != "current"
        for k in t
    )
    if len(listings) != expected:
        raise ValueError("Unexpected fixture listing count")
    return listings


@contextmanager
def workspace(history, tree):
    from nontainer.commons import Commons

    with closing(Store(memory=True, traces={"agex": AgexTraces()})) as store:
        restore(store, history)
        view = Commons(
            store, sessions=history, viewer="current", root=ROOT, **library_options()
        )
        with store.open("current", root=ROOT, mounts=view.mounts) as ws:
            seed_files(ws, tree)
            register_wsgit(ws)
            view.register(ws)
            yield ws, view, verify(ws, view, history)


def solve(provider, *, config, prompt, tree, history, primer):
    with workspace(history, tree) as (ws, view, listings):
        settings = Settings(max_tokens=config["max_tokens"], extra={"timeout": 90})
        agent = Agent(
            provider, primer=primer, settings=settings, max_steps=config["max_steps"]
        )
        with closing(agent.session(ws)) as session:
            start = time.monotonic()
            outcome = session.say(prompt)
            run = session.runs[-1]
            result = {
                "status": outcome.status,
                "message": outcome.message,
                "elapsed": round(time.monotonic() - start, 2),
                "usage": asdict(run.usage),
                "tools": [
                    part.name
                    for m in run.messages
                    for part in m.parts
                    if isinstance(part, ToolCall)
                ],
                "provider_error": provider.failure,
                "verified": listings,
            }
            return result, dump_run(run), export_tree(ws, view.mounts)
