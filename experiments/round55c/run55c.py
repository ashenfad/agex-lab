"""Round 55B owner tasks with identical disposable grants and paired command access."""

import argparse
import fcntl
import shutil
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

import fixture
import friction as study
import nontainer
import sandtrap
import termish
from fixture import OWNER
from nontainer.conformance.corpus import says
from nontainer.virtual_process import Invocation, check_dependencies

from agex_lab.interfaces import digest, freeze
from agex_lab.native_workplace import http
from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental import world as rental
from agex_lab.worlds.snapshots import restore, seal, verify

GRANTS = {"before": (), "after": ("ws-curl", "ws-env")}


def protocol(live, parent):
    return {
        "live": live,
        "parent": parent,
        "order": list(study.matrix()),
        "prompts": study.PROMPTS,
        "models": study.prior.SPECS,
        "limit": study.prior.LIMIT,
        "budget": study.TARGET,
        "grants": GRANTS,
        "sdk": {
            m.__name__: study.sdk(Path(m.__file__).parent)
            for m in (nontainer, sandtrap, termish)
        },
        "hashes": {
            p.name: digest(p.read_bytes())
            for p in [
                Path(__file__),
                *(Path(m.__file__) for m in (study, study.prior, rental, fixture)),
            ]
        },
    }


def script(task, arm):
    if task != "reset" or arm == "before":
        return study.script(task, "after")
    code = f"""import os, json, subprocess
subprocess.run(['ws-env','reset','test'],check=True)
url=os.environ['APP_ORIGIN']+'/api/lessons'
args=['ws-curl','--env','test','-f',url]
res=subprocess.run(args+['--json',json.dumps({study.JO!r})],capture_output=True,text=True,check=True)
assert json.loads(res.stdout)=={study.FIRST!r}
assert json.loads(subprocess.check_output(args))==[{study.FIRST!r}]
"""
    return [
        study.prior.terminal("python - <<'PY'\n" + code + "PY"),
        says(study.FIRST["id"]),
    ]


def trial(base, row, live):
    model, task, _, arm = row
    folder = base.joinpath(*row)
    if (folder / "result.json").exists():
        return
    folder.mkdir(parents=True)
    key = load(base / "protocol.json")["parent"]
    state = restore(base / "start", folder / "world", key)
    dispatches = []
    invoke = Invocation.invoke

    def record(self, argv, data):
        event = {"command": argv[0] if argv else None, "status": None}
        dispatches.append(event)
        status, out, err = invoke(self, argv, data)
        event["status"] = status
        return status, out, err

    config = partial(nontainer.PythonConfig, subprocess_commands=GRANTS[arm])
    with (
        closing(rental.RentalWorld(folder / "world", state)) as world,
        patch.object(rental, "PythonConfig", config),
    ):
        with world.session(OWNER, disposable=True) as (ws, app, tools, primer, mounts):
            assert "ws-env run" in ws.terminal("ws-env --help").stdout
            assert ("subprocess.run" in tools.description("run_python")) == bool(
                GRANTS[arm]
            )
            if task == "reset":
                stale = dict(study.JO, student="Previous rehearsal")
                assert http(app, "/api/lessons", stale, test=True)["status"] == 200
                world.access.clear()
            with patch.object(Invocation, "invoke", record):
                info = study.prior.say(
                    base,
                    folder / "owner",
                    model,
                    (ws, tools, primer, mounts),
                    study.PROMPTS[task],
                    live,
                    script(task, arm),
                    state["history"][OWNER],
                )
            save(folder / "access.json", world.access)
            preview = http(app, "/api/lessons", test=True)
        world.check_history()
    save(
        folder / "result.json",
        {
            "row": row,
            "parent": key,
            "snapshot": seal(folder / "world", state),
            "preview": preview,
            "dispatches": dispatches,
        },
    )
    if info["status"] != "completed":
        raise RuntimeError(info["error"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("--start", type=Path)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    base = args.base
    check_dependencies()
    base.mkdir(exist_ok=True, parents=True)
    with (base / ".study").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        start = base / "start"
        if args.start:
            if not start.exists():
                shutil.copytree(args.start, start)
            key = verify(start, verify(args.start))
        else:
            key = fixture.prepare(start, "clean")
        freeze(base / "protocol.json", protocol(args.live, key))
        with ProcessPoolExecutor(
            max_workers=6, mp_context=get_context("spawn")
        ) as pool:
            jobs = [pool.submit(trial, base, row, args.live) for row in study.matrix()]
            for job in jobs:
                job.result()


if __name__ == "__main__":
    main()
