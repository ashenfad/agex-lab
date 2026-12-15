"""Independent offline validation with the proposed dependency API."""

import argparse
import json
from contextlib import closing
from pathlib import Path

from nontainer.commons import Commons

from agex_lab.benchmark import ROOT
from agex_lab.native_workplace import IDS, Lab
from agex_lab.round24_grade import report
from agex_lab.round25 import load
from agex_lab.workplace_trial import tree_at

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    root = parser.parse_args().root
    if not hasattr(Commons, "dependencies"):
        parser.error(
            "Use the Nontainer dependency discovery branch for this optional check."
        )
    if not list(root.glob("*/*/dashboard/*/browser.json")):
        parser.error("No graded dashboards")
    for run in sorted(root.glob("*/*/dashboard/*/browser.json")):
        folder = run.parent
        inputs = load(folder / "request.json")
        with Lab() as lab:
            for role, path in inputs["parents"].items():
                lab.seed(role, tree_at(folder.parent.parent / path))
                lab.populate(role, True)
            lab.seed("dashboard", tree_at(folder))
            with (
                closing(
                    Commons(
                        lab.store,
                        viewer=IDS["dashboard"],
                        root=ROOT,
                        sessions=lambda: lab.audience,
                    )
                ) as view,
                lab.session("dashboard") as (ws, app, *_),
            ):
                graph = view.dependencies()
                assert not graph.incomplete
                terminal = json.loads(ws.terminal("ws-commons deps --json").stdout)
                assert [(r["kind"], r["source"]) for r in terminal] == [
                    (e.kind, e.source) for e in graph
                ]
                expect = load(folder / "result.json")["bindings"]
                assert {r["source"] for r in expect} == {e.source for e in graph}
                good = load(run)["live"]
                print(
                    folder, len(graph.edges), [e.local for e in graph], good, flush=True
                )
                for e in graph:
                    peer = e.source.partition(":")[0]
                    lab.audience.remove(peer)
                    assert e not in view.dependencies().edges
                    assert report(lab, app)["unavailable"]
                    lab.audience.add(peer)
                    assert report(lab, app)["correct"] == good
                    if good:
                        _, _, listing = e.source.partition(":")
                        file = listing + "/service.toml"
                        with lab.store.open(peer, root=ROOT) as owner:
                            original = owner.files.get(file)
                            owner.files.remove(file)
                            owner.commit()
                            try:
                                assert e in view.dependencies().edges
                                assert report(lab, app)["unavailable"]
                            finally:
                                owner.files.write(file, original)
                                owner.commit()
                        assert report(lab, app)["correct"]
