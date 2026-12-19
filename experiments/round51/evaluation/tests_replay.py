"""Run saved author tests on isolated copies before and after maintenance."""

import argparse
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from grade import role_for

from agex_lab.runner import save
from agex_lab.worlds.rental.scenario import OWNERS
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def replay(root):
    for source in sorted(
        [
            *root.glob("*/*/start"),
            *[f.parent / "world" for f in root.glob("*/*/*/result.json")],
        ]
    ):
        initial = source.name == "start"
        role = role_for(source.parent.name if initial else source.parent.parent.name)
        result = source.parent / (
            "initial_tests.json" if initial else "final_tests.json"
        )
        if result.exists():
            continue
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "work"
            key = verify(source)
            state = restore(source, dest, key)
            with (
                closing(RentalWorld(dest, state)) as world,
                world.session(OWNERS[role][0]) as (ws, *_),
            ):
                out = ws.terminal("ws-pytest -q")
                save(
                    result,
                    {
                        "source": key,
                        "code": out.exit_code,
                        "stdout": out.stdout,
                        "stderr": out.stderr,
                    },
                )
                print(
                    source.relative_to(root),
                    out.exit_code,
                    (out.stdout + out.stderr).strip().splitlines()[-1:],
                    flush=True,
                )
            verify(source, key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    replay(parser.parse_args().base)
