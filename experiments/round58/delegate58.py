"""Reproduce the delegate lookup problem off the live paths, without a provider."""

from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import desk58 as d
import run58 as run


def replay(base, shared):
    base.mkdir()
    source = base / "start"
    dest = base / "world"
    state = run.restore(source, dest, d.seed(source))
    with closing(run.RentalWorld(dest, state)) as world:
        forge = run.forge_for(world)
        sessions = run.Sessions

        def build(ws, *args, **kwargs):
            if shared:
                kwargs["calls"] = world.store.calls(ws.session)
            return sessions(ws, *args, **kwargs)

        with patch.object(run, "Sessions", build):
            run.night(base, base, "sol", world, forge, 1, False)
        (item,) = run.ledger(world)["inventory"]
        with world.store.open(run.BOT, root=run.ROOT, create=False) as ws:
            forge.register(ws)
            probe = ws.terminal(f"ws-env run --from {item['head']} ws-pytest -q")
        assert bool(probe) == shared, (probe.stdout, probe.stderr)
        if not shared:
            assert "Project unavailable" in probe.stderr + probe.stdout
        print(
            "shared" if shared else "default",
            probe.stdout.strip(),
            probe.stderr.strip(),
        )


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        for shared in (False, True):
            replay(Path(tmp) / str(shared), shared)
