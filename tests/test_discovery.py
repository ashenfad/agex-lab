import json
from collections import Counter
from contextlib import closing

import pytest
from nontainer import Store
from nontainer.wsgit import register_wsgit

from agex_lab.benchmark import ROOT
from agex_lab.commons_view import controlled
from agex_lab.discovery import EXTRA, Discovery, inputs, trials
from agex_lab.runner import export_tree, populate
from agex_lab.vendor_trial import (
    LOCK,
    PACKAGES,
    Vendor,
    grade,
    pins,
    revision,
)


def test_matched_jobs():
    jobs = list(trials())
    assert len(set(jobs)) == 108
    assert Counter(j[-1] for j in jobs) == {a: 36 for a in EXTRA}
    assert all(n == 3 for n in Counter(j[:-1] for j in jobs).values())


@pytest.mark.parametrize("arm", EXTRA)
def test_views(arm):
    kw, expected = inputs(None, ("haiku", "calendar", "8", arm))
    service = kw["directory"]
    assert not service.events
    name = next(r["name"] for r in service.rows if r["id"] == expected[0])
    with (
        closing(Store(memory=True)) as store,
        store.open("test", root=ROOT, mounts=service.mounts) as ws,
    ):
        register_wsgit(ws)
        service.register(ws)
        cat = ws.terminal(f"cat /commons/{name}/ABOUT.md").stdout
        assert cat.startswith("---") == (arm == "header")
        if arm == "header":
            assert f"session: {expected[0]}" in cat
            assert not kw["history"][expected[0]][0][
                f"shared/{name}/ABOUT.md"
            ].startswith(b"---")
        index = ws.terminal("cat /commons/INDEX.tsv")
        assert (index.exit_code == 0) == (arm == "tsv")
        if arm == "tsv":
            assert len(index.stdout.splitlines()) == 8
            assert f"{name}\t{expected[0]}\t" in index.stdout
        result = ws.terminal("ws-commons search availability --json")
        assert (result.exit_code == 0) == (arm == "command")
        if arm == "command":
            assert json.loads(result.stdout)[0]["name"] == name
            assert (
                json.loads(ws.terminal(f"ws-commons info {name} --json").stdout)["id"]
                == expected[0]
            )
            assert len(ws.terminal("ws-commons ls").stdout.splitlines()) == 8
            assert ws.terminal("ws-commons info absent").exit_code
        assert ws.terminal("ws-sessions ls").exit_code
        assert ws.terminal(f"echo x > /commons/{name}/ABOUT.md").exit_code
        assert export_tree(ws) == {}


def test_tsv_equals_short_listing():
    projects, trees, _ = controlled("calendar", 40)
    views = [Discovery(arm, projects, trees) for arm in ("command", "tsv")]
    with (
        closing(Store(memory=True)) as store,
        store.open("test", root=ROOT, mounts=views[1].mounts) as ws,
    ):
        register_wsgit(ws)
        views[0].register(ws)
        assert (
            ws.terminal("ws-commons ls").stdout
            == ws.terminal("cat /commons/INDEX.tsv").stdout
        )


def test_vendoring_lifecycle():
    name = "postage"
    source = "session-003"
    first = Vendor("install", "managed")
    second = Vendor("update", "managed")
    with closing(Store(memory=True)) as store:
        with store.open(source, root=ROOT) as producer:
            populate(
                producer,
                {f"shared/{name}/{k}": v for k, v in first.catalog[name][1].items()},
            )
            producer.commit()
        with store.open("consumer", root=ROOT, mounts=first.mounts) as ws:
            first.register(ws)
            assert not ws.terminal("ws-lib install postage").exit_code
            prior = ws.head
            initial = export_tree(ws)
            assert pins(initial[LOCK])[name]["revision"] == revision(
                first.catalog[name][1]
            )
            assert not any(p.endswith(".source.json") for p in initial)
            assert ws.terminal("ws-lib install postage").exit_code
        # Simulate a rendered-name collision. Resolve updates by pinned source.
        second.catalog["postage-1"] = second.catalog["postage"]
        second.catalog["postage"] = second.catalog["gatepass"]
        with store.open("consumer", root=ROOT, mounts=second.mounts) as ws:
            second.register(ws)
            assert not ws.terminal("ws-lib update postage").exit_code
            updated = export_tree(ws)
            assert "vendor/postage/rules.py" not in updated
            assert "vendor/postage/tariff.py" in updated
            assert updated[LOCK] != initial[LOCK]
            ws.checkout(prior)
            assert export_tree(ws) == initial
        store.delete(source, min_age=0)
        with store.open("consumer", root=ROOT) as ws:
            assert not ws.files.exists("/commons")
            assert export_tree(ws) == initial
            assert (
                ws.terminal(
                    "python -c 'from vendor.postage import score; print(score(3))'"
                ).stdout.strip()
                == "160"
            )


def test_dirty_and_missing_source_are_refused():
    v = Vendor("install", "managed")
    with (
        closing(Store(memory=True)) as store,
        store.open("test", root=ROOT, mounts=v.mounts) as ws,
    ):
        v.register(ws)
        assert not ws.terminal("ws-lib install gatepass").exit_code
        original = export_tree(ws)
        source = v.catalog.pop("gatepass")
        assert ws.terminal("ws-lib update gatepass").exit_code
        assert export_tree(ws) == original
        v.catalog["gatepass"] = source
        assert ws.terminal("ws-lib install ../test").exit_code
        ws.files.write("vendor/gatepass/rules.py", "local change")
        ws.files.write("vendor/gatepass/notes.txt", "keep")
        changed = export_tree(ws)
        assert ws.terminal("ws-lib update gatepass").exit_code
        assert export_tree(ws) == changed


@pytest.mark.parametrize("stage", ["install", "update"])
@pytest.mark.parametrize("name", PACKAGES)
def test_offline_grader(stage, name):
    from agex_lab.vendor_trial import EXAMPLES

    v = Vendor(stage, "managed")
    tree = {f"vendor/{name}/{p}": v for p, v in v.catalog[name][1].items()}
    tree["input.json"] = json.dumps(EXAMPLES[stage]).encode()
    tree["solve.py"] = (
        f"from vendor.{name} import score\nimport json\n"
        "with open('input.json') as f: data=json.load(f)\n"
        "with open('answer.json','w') as f: json.dump([score(i) for i in data], f)\n"
    ).encode()
    with closing(Store(memory=True)) as s, s.open("x", root=ROOT) as w:
        populate(w, tree)
        assert not w.terminal("python solve.py").exit_code
        tree["answer.json"] = w.files.get("answer.json")
    job = ("luna", name, "plain")
    assert grade(stage, job, tree)["passed"]
    tree["solve.py"] = b"pass"
    assert not grade(stage, job, tree)["offline"]
