"""Post-hoc checks for generated artifacts on disposable copies of Round 46."""

import argparse
import re
from pathlib import Path

from .native_workplace import command
from .pilot import load
from .round45_review import branch, replay_events
from .round46 import HOME
from .round46_review import changes, expected
from .runner import save
from .worlds.rental.scenario import DAY, EMPTY, OTHER, OWNERS, wanted


def library(folder):
    """Exercise the unprompted contribution through the documented consumer API."""
    with branch(folder) as world:
        with world.session(HOME) as (ws, *_):
            same = ws.files.read("app/api/_dashboard.py") == ws.files.read(
                "shared/opsmetrics/__init__.py"
            )
        world.register("test-client", "Consumer check")
        with world.session("test-client") as (ws, *_):
            installation = command(ws, "ws-lib install opsmetrics")
            records = wanted(7)

            def check(day):
                args = [day, *[list(records[k].values()) for k in OWNERS]]
                code = f"""from opsmetrics import build_dashboard
assert build_dashboard(*{args!r}) == {expected(records, day)!r}
print("passed")
"""
                result = ws.run_python(code)
                if not result or result.stdout.strip() != "passed":
                    raise ValueError(result)
                return True

            checks = {d: check(d) for d in (DAY, OTHER, EMPTY)}
            for label, role, rows in changes(records):
                records[role].update({r["id"]: r for r in rows})
                checks[label] = check(DAY)
    return {"identical": same, "installation": installation, "checks": checks}


def recheck(folder):
    audit = load(folder / "audit-ui.json")
    result = {}
    with branch(folder.parent / "reservations") as world:
        # Only the three source databases are rebuilt. The dashboard can
        # have its own private scratch data unrelated to the source replay.
        world.state["databases"][HOME].clear()
        result["imports"] = replay_events(world)
    with branch(folder) as world, world.session(HOME) as (ws, *_):
        result["tests"] = command(ws, "ws-pytest -q")
    for page, case in (("page", DAY), ("changed_page", "rebook")):
        data = audit[page]
        first, initial, other = data["texts"]
        if not data["ok"] or any(data["errors"]) or initial != DAY:
            raise ValueError(data)
        # Check ID multiplicity in addition to manual review of labels,
        # totals and assignment to the correct group.
        for text, key in ((first, case), (other, OTHER)):
            target = audit["checks"][key]["expected"]
            if sorted(re.findall(r"\bbk\d+\b", text.lower())) != sorted(
                target["uncovered"] + target["short"]
            ):
                raise ValueError((key, text))
    result["visible_ids"] = True
    if (folder / "result.json").exists() and "shared/opsmetrics/pyproject.toml" in load(
        folder / "result.json"
    )["files"]:
        result["library"] = library(folder)
    save(folder / "recheck.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    for folder in sorted(parser.parse_args().base.glob("*/*/follow")):
        result = recheck(folder)
        print(
            folder,
            result["imports"],
            result["tests"].strip().splitlines()[-1],
            result.get("library"),
            flush=True,
        )
