"""Round 8 follow-up. Preserve the owner and curator heads across real turns."""

import argparse
import json
import shlex
import shutil
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import copy
from functools import partial
from multiprocessing import get_context
from pathlib import Path

from .benchmark import ROOT, archive
from .cedar import OWNERS, PROMPTS, grade, inputs
from .commons import RESERVE_LIMIT, StudyMeter, protocol
from .evolution import ACCESS, CONFIG, PRIMER, manifest
from .library_options import library_options
from .pilot import load, restore_files
from .runner import (
    MODELS,
    Agent,
    AgexTraces,
    Live,
    Settings,
    Store,
    dump_run,
    export_tree,
    populate,
    register_wsgit,
    restore,
    save,
)

ARMS = ("silent", "commands", "qualified")


def open_store(path):
    return closing(Store(path, traces={"agex": AgexTraces()}))


def snapshot(store, names):
    out = {}
    for name in names:
        with store.open(name, root=ROOT, create=False) as ws:
            out[name] = (ws.head, export_tree(ws))
    return out


def links(before, after, arm):
    commands = []
    if arm == "silent":
        return commands
    for sid, (head, tree) in sorted(after.items()):
        for path, body in sorted(tree.items()):
            if before[sid][1].get(path) != body:
                ref = sid if arm == "commands" else f"{sid}@{head[:12]}"
                commands.append((f"ws-git show {shlex.quote(ref + ':' + path)}", body))
    return commands


def play(store, base, model, stage, key, viewer, sessions, changes=()):
    from nontainer.commons import Commons

    folder = base / model / key
    folder.mkdir(parents=True, exist_ok=True)
    meter = StudyMeter(base, RESERVE_LIMIT, model, model + "/" + key)
    provider = Live(meter)
    client = provider.model.provider.client
    timeout = copy(client.timeout)
    timeout.connect = 30
    client.timeout = timeout
    view = Commons(
        store, sessions=sessions, viewer=viewer, root=ROOT, **library_options()
    )
    primer = PRIMER + "\n" + ACCESS
    if changes:
        primer += "\nChanged files since your last turn (read commands)\n" + "\n".join(
            cmd for cmd, _ in changes
        )
    primer += "\n" + view.primer
    save(
        folder / "request.json",
        {"primer": primer, "prompt": PROMPTS[stage], "settings": CONFIG},
    )
    with store.open(viewer, root=ROOT, mounts=view.mounts) as ws:
        register_wsgit(ws)
        view.register(ws)
        for cmd, expected in changes:
            r = ws.terminal(cmd)
            if not r or r.stdout.rstrip("\n").encode() != expected.rstrip(b"\n"):
                raise ValueError(f"Unverifiable change: {cmd}")
        populate(ws, inputs(stage))
        agent = Agent(
            provider,
            primer=primer,
            settings=Settings(max_tokens=CONFIG["max_tokens"], extra={"timeout": 90}),
            max_steps=CONFIG["max_steps"],
        )
        with closing(agent.session(ws)) as session:
            outcome = session.say(PROMPTS[stage])
            trace = dump_run(session.runs[-1])
            tree = export_tree(ws, view.mounts)
    save(folder / "trace.json", trace)
    (folder / "tree.tar").write_bytes(archive(tree))
    save(
        folder / "result.json",
        {
            "status": outcome.status,
            "requests": len(meter.calls),
            "usd": sum(c["usd"] for c in meter.calls),
            "provider_error": provider.failure,
        },
    )
    if provider.failure or outcome.status == "interrupted":
        raise RuntimeError(f"Provider stopped at {folder}")
    score = grade(tree, stage)
    save(folder / "grade.json", score)
    print(model, key, outcome.status, score, flush=True)


def world(model, *, source, base):
    path = base / model / "store"
    names = [*OWNERS, "directory"]
    with open_store(path) as store:
        restore(store, {s: restore_files(source / model / s / "seed") for s in OWNERS})
        play(store, base, model, "curate", "curate", "directory", OWNERS)
        before = snapshot(store, names)
        restore(store, {"calendar": restore_files(source / model / "change" / "seed")})
        play(store, base, model, "refresh", "refresh", "directory", OWNERS)
        after = snapshot(store, names)
        restore(
            store,
            {
                "workshop": restore_files(source / model / "meeting" / "shelf"),
                "current": restore_files(source / model / "trip" / "shelf"),
            },
        )
        heads = {
            k: v[0] for k, v in snapshot(store, [*names, "workshop", "current"]).items()
        }
        save(
            base / model / "heads.json",
            {"before": {k: v[0] for k, v in before.items()}, "after": heads},
        )
    # All arms resume the same trip and see the same source history.
    for arm in ARMS:
        dest = base / model / arm / "store"
        shutil.copytree(path, dest)
        with open_store(dest) as store:
            if {k: v[0] for k, v in snapshot(store, heads).items()} != heads:
                raise ValueError("Changed heads")
            play(
                store,
                base,
                model,
                "latest",
                arm,
                "current",
                [*names, "workshop"],
                links(before, after, arm),
            )


def run(source, base):
    if load(source / "manifest.json") != json.loads(json.dumps(manifest())):
        raise ValueError("Check the Round 8 sources")
    base.mkdir(parents=True, exist_ok=False)
    save(
        base / "manifest.json",
        {"study": "continuity", "code": protocol(["continuity"]), "source": manifest()},
    )
    with ProcessPoolExecutor(max_workers=2, mp_context=get_context("spawn")) as pool:
        list(pool.map(partial(world, source=source, base=base), MODELS))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.source.resolve(), args.output.resolve())
