"""Offline replay of frozen workplace applications. Never calls a model."""

import argparse
import json
import tomllib
from pathlib import Path

from nontainer.apps import request

from .pilot import load
from .runner import save
from .workplace import DAY, EMPTY, OWNERS, expected
from .workplace_services import Lab
from .workplace_trial import jobs, setup, tree_at

UNAVAILABLE = {"error": "unavailable"}


def observe(lab, runtime, day):
    start = len(lab.calls)
    response = runtime.dispatch(request("GET", "/api/report?day=" + day))
    try:
        data = json.loads(response.content)
    except ValueError:
        data = None
    return {"status": response.status, "body": data, "calls": lab.calls[start:]}


def correct(observation, role, changed=False, day=DAY):
    sessions = {
        e["source"].partition(":")[0]
        for e in observation["calls"]
        if e["status"] == 200 and e["params"].get("day") == day
    }
    required = set(OWNERS.values()) if role == "dashboard" else {OWNERS["staffing"]}
    return (
        observation["status"] == 200
        and observation["body"] == expected(role, changed, day)
        and required <= sessions
    )


def probe_browser(runtime):
    # Trigger the app's own event handlers. Record visible text for review,
    # including cases where the page displays hours instead of minutes.
    select_day = f"""(() => {{
        const d=document.querySelector('input[type=date]');
        if(!d) return 'no date input';
        d.value='{DAY}';
        for(const ev of ['input','change']) d.dispatchEvent(new Event(ev,{{bubbles:true}}));
        const submit=[...document.querySelectorAll('button')].find(b=>
            /^(load|view|refresh|show|apply)/i.test(b.innerText.trim()));
        if(submit) submit.click();
        return d.value;
    }})()"""
    result = runtime.test_app(
        [{"eval": select_day}, {"wait": 500}, {"eval": "document.body.innerText"}],
        max_screenshots=0,
    )
    return {
        "ok": result.ok,
        "actions": [r.to_dict() for r in result.results],
        "errors": [*result.page_errors, *result.failed_requests, *result.rejected],
        "load_error": result.load_error,
    }


def replay(lab, role, browser=False):
    publication = lab.publish(role)
    result = {}
    with lab.session(role, publication) as (_, runtime, *_):
        result["initial"] = observe(lab, runtime, DAY)
        if browser:
            result["before_ui"] = probe_browser(runtime)
        for owner in lab.writers:
            lab.populate(owner, True)
        result["changed"] = observe(lab, runtime, DAY)
        if browser:
            result["after_ui"] = probe_browser(runtime)
        result["empty"] = observe(lab, runtime, EMPTY)
        result["live"] = all(
            (
                correct(result["initial"], role),
                correct(result["changed"], role, True),
                correct(result["empty"], role, True, EMPTY),
            )
        )
        # A package alias can stay pinned while the human-readable name vanishes.
        names = lab.names.copy()
        lab.names.clear()
        result["unnamed"] = observe(lab, runtime, DAY)
        lab.names.update(names)
        for owner in OWNERS if role == "dashboard" else ["staffing"]:
            removed = {s for s in lab.grants if s.startswith(OWNERS[owner] + ":")}
            lab.grants -= removed
            result["without_" + owner] = observe(lab, runtime, DAY)
            lab.grants.update(removed)
        result["denial"] = result["live"] and all(
            v["body"] == UNAVAILABLE
            and any(call["status"] == "access_denied" for call in v["calls"])
            for k, v in result.items()
            if k.startswith("without_")
        )
        result["restored"] = observe(lab, runtime, DAY)
        result["recovered"] = correct(result["restored"], role, True)
    return result


def review(base, model, arm, role, browser=False):
    folder = base / model / arm / role
    tree = tree_at(folder)
    pins = tomllib.loads(tree.get("ws-libs.toml", b"").decode()).get("libraries", {})
    with Lab() as lab:
        parents = setup(lab, base / model, arm, role)
        if parents != load(folder / "result.json")["parents"]:
            raise ValueError("Checkpoint drift")
        lab.seed(role, tree)
        result = replay(lab, role, browser)
        result["pins"] = list(pins)
        result["name_independent"] = correct(result["unnamed"], role, True)
        result["available"] = sorted(lab.names)
    if arm == "organic" and not result["live"]:
        # Can an app written before the providers shared start working once
        # access and the standard listings appear, without another agent turn?
        with Lab() as lab:
            setup(lab, base / model, "raw", role)
            lab.seed(role, tree)
            with lab.session(role, lab.publish(role)) as (_, runtime, *_):
                result["late"] = observe(lab, runtime, DAY)
                result["late_success"] = correct(result["late"], role)
    if pins and result["live"]:
        # Leave installed files in place but disable calls into the package.
        # Only run this counterfactual on a disposable copy of the submission.
        for name in pins:
            path = f"vendor/{name}/__init__.py"
            with Lab() as lab:
                setup(lab, base / model, arm, role)
                lab.seed(
                    role,
                    tree | {path: tree[path] + b"\nraise ValueError('disabled')\n"},
                )
                with lab.session(role, lab.publish(role)) as (_, runtime, *_):
                    result.setdefault("needed", {})[name] = not correct(
                        observe(lab, runtime, DAY), role
                    )
    save(folder / ("browser.json" if browser else "grade.json"), result)
    print(
        model,
        arm,
        role,
        {
            k: result[k]
            for k in (
                "live",
                "denial",
                "recovered",
                "name_independent",
                "pins",
                "available",
            )
        },
        flush=True,
    )


def summarize(base, browser=False):
    """Cross-check the request ledger, exposures and saved replays."""
    ledger = load(base / "ledger.json")
    if any(row["reserved"] for row in ledger):
        raise ValueError("Unsettled request")
    summary = {}
    for batch in jobs():
        for model, arm, role in batch:
            folder = base / model / arm / role
            label = f"{model}/{arm}/{role}"
            result = load(folder / "result.json")
            billed = [row for row in ledger if row["label"] == label]
            if (
                len(billed) != result["requests"]
                or sum(row["usd"] for row in billed) != result["usd"]
            ):
                raise ValueError(f"Ledger mismatch for {label}")
            tree_at(folder)
            entry = summary[label] = {
                key: result[key]
                for key in ("status", "requests", "usd", "page", "calls", "offers")
            }
            if role in OWNERS:
                entry["imports"] = result["imports"]
                continue
            parts = [
                p for m in load(folder / "trace.json")["messages"] for p in m["parts"]
            ]
            commands = [str(p["args"]) for p in parts if p["kind"] == "tool_call"]
            entry["discovery"] = any(
                "ws-commons" in c or "/commons" in c for c in commands
            )
            entry["client_in_results"] = any(
                "Optional Python client" in str(p["content"])
                for p in parts
                if p["kind"] == "tool_result"
            )
            entry["install_attempt"] = any("ws-lib install" in c for c in commands)
            scores = load(folder / ("browser.json" if browser else "grade.json"))
            entry.update(
                {
                    k: scores[k]
                    for k in (
                        "live",
                        "denial",
                        "recovered",
                        "name_independent",
                        "pins",
                        "late_success",
                        "needed",
                    )
                    if k in scores
                }
            )
            if browser:
                entry["rendered"] = all(
                    rendered(scores[key], role, changed)
                    for key, changed in (("before_ui", False), ("after_ui", True))
                )
    if sum(e["requests"] for e in summary.values()) != len(ledger):
        raise ValueError("Unmatched requests")
    save(base / ("browser-summary.json" if browser else "summary.json"), summary)
    print(
        len(summary),
        "turns,",
        len(ledger),
        "requests, estimated USD",
        round(sum(r["usd"] for r in ledger), 3),
    )


def rendered(probe, role, changed):
    """A conservative text check. Review hours-only and custom UIs manually."""
    if not probe["ok"] or probe["errors"] or not probe["actions"]:
        return False
    text = probe["actions"][-1]["value"] or ""
    answer = expected(role, changed)
    return (
        all(str(minutes) in text for minutes in answer["paid"].values())
        and all(pickup in text for pickup in answer.get("issues", {}))
        and (role != "dashboard" or ("r6" in text) == changed)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--arm")
    parser.add_argument("--role", choices=("analytics", "dashboard"))
    parser.add_argument("--summary-only", action="store_true")
    args = parser.parse_args()
    if args.summary_only:
        summarize(args.base, args.browser)
        raise SystemExit
    for batch in jobs():
        for model, arm, role in batch:
            if (
                role not in OWNERS
                and (not args.model or model == args.model)
                and (not args.arm or arm == args.arm)
                and (not args.role or role == args.role)
            ):
                review(args.base, model, arm, role, args.browser)
    if not (args.role or args.model or args.arm):
        summarize(args.base, args.browser)
