"""Round 23. One author, two independent consumers, a repair and an upgrade."""

import argparse
import fcntl
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from unittest.mock import patch

from nontainer.adapters.tools import Toolset
from nontainer.apps import AppsConfig, BrowserLibraries, skill_mounts

from . import ergonomics
from . import workplace_services as service
from .benchmark import archive
from .ergonomics import EXTRA, SPECS, Meter, sdk
from .interfaces import digest, freeze
from .pilot import load
from .runner import MODELS, Agent, Live, Settings, dump_run, export_tree, save
from .sharing import restore
from .workplace import REFERENCE, offer, records
from .workplace_trial import PILOT, tree_at

TARGET = 4.0
STAGES = ("author", "analytics", "dashboard", "fix", "upgrade")
TECH = {
    "esm": "plain JavaScript ES modules and DOM",
    "tsx": "React and a TypeScript JSX component (TSX)",
}
GRID = """Each shift should have one visible row with data-shift set to its ID, displaying the ID, site and local start–end times in HH:MM. Don't show sick workers. Choose accessible markup. Never hardcode records."""
TASKS = {
    "author": """Finish my rental shift scheduler's page for 2026-12-15. GET api/records?day=2026-12-15 already returns an array of shifts (id, site, start and end in minutes from midnight, certified and sick booleans). Leave the API intact. I want the shift grid reusable by my other apps. Make that possible with a short usage example. Use it here too.""",
    "analytics": """Build a read-only staffing analytics page for 2026-12-15 using my existing live staffing data. Show a shift grid for the certified workers only. Let me switch between North (default) and South via a native select#site with those values. Match my scheduler's look.""",
    "dashboard": """Build a compact daily dashboard for 2026-12-15 from my live staffing and inventory data. Include the same shift grid as my scheduler for both sites and a total of pickup reservations (count pickup records, not units) as a number in #pickups. Report unavailable data clearly.""",
    "fix": """Make an accessibility improvement to the reusable shift grid for all my apps. Every shift row should have aria-label starting with 'Shift ' followed by its ID, e.g. 'Shift A'. Preserve the public API and make the improvement available to other sessions.""",
    "upgrade": """The scheduler owner has made an accessibility improvement to its shift grid. Please adopt it on this dashboard, retaining the live data and current features. Check that each shift row's aria-label starts with 'Shift ' followed by its ID.""",
}
INTRO = """Work in /root/task. No network. Read skills/building-apps/SKILL.md and test your app with test_app. For live reads use the service names in Commons descriptions from your own app/api Python handler. from host import services. Call services.get(name, "/api/records", {"day":"2026-12-15"}). An error dict means unavailable. No credentials. Use the terminal, finish in place and give a concise summary."""
REACT = """React is provided. In app/index.html include a #root div and <script type="module" src="vendor/jsx-loader.js" data-app="app.jsx"></script>. The loader handles one JSX entry app/app.jsx. Use createRoot from react-dom/client. No npm or external libraries."""


def app_config(assets):
    imports = dict.fromkeys(
        ("react", "react/jsx-runtime", "react-dom/client", "react-dom"),
        "./vendor/react.min.js",
    )
    return AppsConfig(
        script_hosts=(),
        static_assets={"vendor": assets},
        browser_libraries=BrowserLibraries(imports, assets / "sucrase.min.js"),
    )


def prepare(lab, folder, stage):
    if stage in ("author", "fix"):
        if stage == "fix":
            restore(lab, "staffing", [folder / "author"])
        else:
            lab.seed("staffing", {"app/api/records.py": REFERENCE})
        return "staffing"
    parent = tree_at(folder / ("fix" if stage == "upgrade" else "author"))
    shared = {
        k: v
        for k, v in parent.items()
        if k.startswith("shared/") and not k.endswith("/service.toml")
    }
    lab.add(
        "staffing",
        shared | offer("staffing", "raw") | {"app/api/records.py": REFERENCE},
    )
    lab.add("inventory", offer("inventory", "raw") | {"app/api/records.py": REFERENCE})
    if stage == "upgrade":
        restore(lab, "dashboard", [folder / "dashboard"])
    return "dashboard" if stage == "upgrade" else stage


def setup(app):
    return patch.multiple(service, APP=app, skill_mounts=partial(skill_mounts, app))


def execute(job, *, base, assets, target):
    model, arm, stage = job
    label = "/".join(job)
    folder = base / model / arm
    dest = folder / stage
    dest.mkdir(exist_ok=True, parents=True)
    if (dest / "result.json").exists():
        return
    meter = Meter(base, model, label)
    app = app_config(assets)
    with (
        setup(app),
        service.Lab() as lab,
        patch.dict(MODELS, EXTRA),
        patch.object(ergonomics, "TARGET", target),
    ):
        role = prepare(lab, folder, stage)
        with lab.session(role) as (ws, rt, mounts, primer):
            if role == "staffing":
                for row in records(role):
                    ws.runtime.python_config.host_objects["db"].put(row)
            tools = Toolset(ws, apps=rt, vision=False)
            system = INTRO + "\n" + primer + ("\n" + REACT if arm == "tsx" else "")
            prompt = TASKS[stage] + " Use " + TECH[arm] + ". " + GRID
            provider = Live(meter)
            agent = Agent(
                provider,
                primer=system,
                max_steps=14,
                settings=Settings(max_tokens=3600, extra={"timeout": 90}),
            )
            with closing(agent.session(ws, toolset=tools)) as session:
                save(
                    dest / "request.json",
                    {"prompt": prompt, "system": session._system().text},
                )
                out = session.say(prompt)
                save(dest / "trace.json", dump_run(session.runs[-1]))
                tree = export_tree(ws, mounts)
                save(dest / "calls.json", lab.calls)
                if provider.failure or out.status == "interrupted":
                    raise RuntimeError(f"{label}: {provider.failure}")
    data = archive(tree)
    (dest / "tree.tar").write_bytes(data)
    result = {
        "status": out.status,
        "tree": digest(data),
        "requests": len(meter.calls),
        "usd": sum(c["usd"] for c in meter.calls),
        "pinned": "ws-libs.toml" in tree,
        "entries": [k for k in tree if k.endswith("/dist/index.js")],
    }
    save(dest / "result.json", result)
    print(label, result, flush=True)


def check_resume(base):
    ledger = base / "ledger.json"
    if ledger.exists() and any(
        entry["reserved"] or not (base / entry["label"] / "result.json").is_file()
        for entry in load(ledger)
    ):
        raise ValueError("Inspect interrupted run before resuming")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument(
        "--assets",
        type=Path,
        default=Path("../nontainer-studio/nontainer_studio/appassets"),
    )
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--target", type=float, default=TARGET)
    args = parser.parse_args()
    base = args.base
    assets = args.assets.resolve()
    base.mkdir(parents=True, exist_ok=True)
    with (base / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check_resume(base)
        freeze(
            base / "manifest.json",
            {
                "models": {m: SPECS[m] for m in PILOT},
                "arms": TECH,
                "stages": STAGES,
                "sdk": sdk(),
                "code": digest(Path(__file__).read_bytes()),
                "assets": {p.name: digest(p.read_bytes()) for p in assets.glob("*.js")},
                "target": args.target,
            },
        )
        if args.live:
            with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
                for stages in (
                    ["author"],
                    ["analytics", "dashboard", "fix"],
                    ["upgrade"],
                ):
                    jobs = [(m, a, s) for s in stages for m in PILOT for a in TECH]
                    list(
                        pool.map(
                            partial(
                                execute, base=base, assets=assets, target=args.target
                            ),
                            jobs,
                        )
                    )


if __name__ == "__main__":
    main()
