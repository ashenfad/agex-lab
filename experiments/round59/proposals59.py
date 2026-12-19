"""Test the proposed repairs at filing time, independently of later owner actions."""

import argparse
import csv
import json
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import desk59 as d
import run59 as run
from score59 import FRESH, checks

from agex_lab.pilot import load
from agex_lab.runner import save
from agex_lab.worlds.rental.world import RentalWorld
from agex_lab.worlds.snapshots import restore, verify


def program(role, rows):
    """Generate literal calls to the old integration on a clean test database."""
    route = d.OWNERS[role][2]
    lines = [
        "from host import call",
        f"for row in {rows!r}:",
        f"    assert call({route!r},'POST',json=row).status in (200,201,204)",
    ]
    for name, handler, params, want in checks(role, 0, rows):
        if name not in {d.LEGACY.get(role), "totals"}:
            continue
        lines.append(f"result=call({handler!r},params={params!r})")
        lines.append(
            f"assert result.status==200 and result.json=={want!r}, (result.status,result.json)"
        )
    return "\n".join(lines)


# Post-hoc probe for an unsolicited extension of the inventory API.
BATCH = """from host import call
import json
date="2033-11-18"
left=dict(as_of=date,depot="west",sku="drill",id="a",physical=8,damaged=1,held=1)
right=dict(left,id="b",physical=3)
def get():
    return call("totals",params={"as_of":date}).json["physical"]
conflict=call("stock","POST",json=[left,right])
before=get()
valid=call("stock","POST",json=[left,dict(right,sku="saw")])
print(json.dumps([conflict.status,before,valid.status,get()]))
"""


def check(folder, rec, role, item):
    sid = d.SIDS[role]
    num = item["number"]
    src = folder / "world"
    checks = {}
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "copy"
        state = restore(src, path, rec["snapshot"])
        with (
            closing(RentalWorld(path, state)) as world,
            world.session(
                sid, disposable=True, subprocess=True, forge=run.forge_for(world)
            ) as (ws, *_),
        ):
            before = ws.ref
            assert ws.terminal(f"ws-gh pr diff {num}")
            prefix = f"ws-gh pr run {num} -- "
            for tag, rows in [
                ("original", list(d.DATA[role].values())),
                ("held_out", FRESH[role]),
            ]:
                code = program(role, rows)
                command = "python - <<'PY'\n" + code + "\nPY"
                baseline = ws.terminal("ws-env run " + command)
                patched = ws.terminal(prefix + command)
                for outcome in (baseline, patched):
                    assert (
                        outcome or "AssertionError" in outcome.stdout + outcome.stderr
                    ), outcome
                checks["base_" + tag] = bool(baseline)
                checks["pr_" + tag] = bool(patched)
            checks["batch_base"] = checks["batch_pr"] = ""
            if role == "inventory" and "batch" in item["title"].lower():
                for name, where in (
                    ("batch_base", "ws-env run "),
                    ("batch_pr", prefix),
                ):
                    outcome = ws.terminal(where + "python - <<'PY'\n" + BATCH + "\nPY")
                    assert outcome, outcome
                    checks[name] = json.dumps(
                        json.loads(outcome.stdout.strip().splitlines()[-1])
                    )
            suite = ws.terminal(prefix + "ws-pytest -q")
            checks["suite"] = bool(suite)
            assert ws.ref == before
            assert all(r[:2] == ["test", sid] for r in world.access)
    verify(src, rec["snapshot"])
    return checks


def proposals(base, partial=False):
    for model in load(base / "protocol.json")["models"]:
        for day in range(1, 5):
            folder = run.path(base, model, "curated", day, "review")
            if partial and not (folder / "result.json").exists():
                continue
            rec = load(folder / "result.json")
            for role in d.ROLES:
                for item in rec["after"][role][len(rec["before"][role]) :]:
                    if item["kind"] == "pr":
                        result = {
                            "model": model,
                            "day": day,
                            "role": role,
                            "number": item["number"],
                        }
                        tag = sha256(
                            Path(__file__).read_bytes()
                            + Path(run.__file__).with_name("score59.py").read_bytes()
                            + rec["snapshot"].encode()
                        ).hexdigest()
                        saved = folder / f"replay-{role}-{item['number']}.json"
                        verify(folder / "world", rec["snapshot"])
                        if not saved.exists() or load(saved)["tag"] != tag:
                            save(
                                saved,
                                {"tag": tag, "checks": check(folder, rec, role, item)},
                            )
                        result.update(load(saved)["checks"])
                        print(result, flush=True)
                        yield result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("base", type=Path)
    cli.add_argument("--partial", action="store_true")
    args = cli.parse_args()
    rows = list(proposals(args.base, args.partial))
    if rows and not args.partial:
        with (args.base / "proposals.csv").open("w", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
