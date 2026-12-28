"""The spending guard, and a real Hub on scripted or local stand-in models."""

import json
import os
import re
import threading
from contextlib import contextmanager
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from agex.record import load_run
from agex.traces import AgexTraces
from nontainer.conformance.corpus import calls, fails, says
from nontainer.traces import Trace

from agex_lab.benchmark import unpack
from agex_lab.hub import START, Budget, Fork, Hub, HubError, Refused, price_of, problem
from agex_lab.hub_find import READER, SCRIPT, SESSIONS, trial
from agex_lab.pilot import load

needs_hub = pytest.mark.skipif(bool(problem()), reason=str(problem()))
needs_chromium = pytest.mark.skipif(
    not os.getenv("AGEX_LAB_BROWSER"), reason="Requires Chromium"
)
CALL = {"bytes": 8_000, "images": 0, "max_output": 5_000}
USAGE = {
    "input_tokens": 1_000,
    "output_tokens": 500,
    "cache_read_tokens": 0,
    "cache_write_tokens": 0,
}


def pretend(input_tokens=0, output_tokens=0, **_):
    """A dollar for every million tokens. Nothing here costs money."""
    return (input_tokens + output_tokens) / 1e6


def shell(command):
    return calls("terminal", command=command)


def outputs(session):
    parts = [p for r in session.runs for m in r["messages"] for p in m["parts"]]
    return "\n".join(p["content"] for p in parts if p["kind"] == "tool_result")


# -- the guard by itself ---------------------------------------------------------


def test_budget_stops_before_the_limit(tmp_path):
    # Each call reserves 1.5 cents and settles at 0.15.
    budget = Budget(tmp_path / "ledger.json", 0.032, pretend)
    first, silent = budget.reserve(**CALL), budget.reserve(**CALL)
    with pytest.raises(Refused):
        budget.reserve(**CALL)
    assert budget.stopped and budget.spent == pytest.approx(0.03)
    budget.settle(first, USAGE)
    budget.settle(silent, None)
    budget.settle(silent, USAGE | {"input_tokens": 0})
    assert budget.spent == pytest.approx(0.0165)
    # Another process on the same ledger sees both calls.
    again = Budget(tmp_path / "ledger.json", 0.032, pretend)
    assert again.reserve(**CALL) == 2
    with pytest.raises(Refused):
        again.reserve(**CALL)
    assert [r["reserved"] for r in load(again.path)] == [False, True, True]


def test_budget_stops_after_an_underestimate(tmp_path):
    budget = Budget(tmp_path / "ledger.json", 10, pretend)
    budget.settle(budget.reserve(**CALL), USAGE | {"input_tokens": 900_000})
    assert budget.spent == pytest.approx(0.9005)
    with pytest.raises(Refused, match="more than its reservation"):
        budget.reserve(**CALL)


def test_prices():
    price = price_of("anthropic:claude-haiku-5-5")
    assert 0 < price(**USAGE) < price(**USAGE | {"cache_write_tokens": 1_000})
    with pytest.raises(LookupError):
        price_of("anthropic:no-such-model")
    with pytest.raises(ValueError, match="budget"):
        Hub({}, model="anthropic:claude-haiku-5-5")


# -- a real Hub --------------------------------------------------------------------


@needs_hub
def test_example_round(tmp_path):
    result = trial(tmp_path / "find")
    assert result["correct"] and result["evidence"] and result["unchanged"]
    assert result["status"] == "completed" and result["tools"] == 2
    folder = tmp_path / "find/sessions"
    # The scripted reader goes on whatever a command says.
    assert "Workshop service register" in str(load(folder / READER / "trace-1.json"))
    assert unpack((folder / "workshop/tree.tar").read_bytes())["service/register.csv"]
    # Nontainer renders the stored run as the Hub's stack did.
    run = load(folder / READER / "trace-1.json")
    rendered = Trace(
        [AgexTraces().read(run)], session=READER, commit="", harness="agex"
    ).files()
    events = {k: v for k, v in rendered.items() if "/events/" in k}
    assert len(events) == 4
    for path, text in events.items():
        assert (folder / READER / "trace" / path).read_text() == text


@needs_hub
def test_a_built_in_skill_can_be_withheld():
    look = {"a": [shell("ls skills"), says("Done.")]}
    for withheld in ((), ("shared-libraries",)):
        with Hub({"a": {}}, script=look, withheld=withheld) as hub:
            hub.send("a", "Which skills are there?")
            listed = outputs(hub.collect()["a"])
        assert "delegation" in listed
        assert ("shared-libraries" in listed) == (not withheld)
    with pytest.raises(HubError, match="no skill named"):
        Hub({}, script={}, withheld=["no-such-skill"]).__enter__()


@needs_hub
def test_guard_stops_a_hub(tmp_path):
    loop = [shell(f"echo {i} >> steps.txt") for i in range(50)]
    budget = Budget(tmp_path / "ledger.json", 0.1, pretend, label="loop")
    with Hub(
        {"a": {}, "b": {}}, script={"a": [fails()], "b": loop}, budget=budget
    ) as hub:
        hub.send("a", "This request never reports what it cost")
        hub.send("b", "Keep going")
        sessions = hub.collect()
    lost, *rows = load(budget.path)
    assert lost["session"] == "a" and lost["reserved"] and lost["usd"] > 0
    assert sessions["a"].runs[-1]["status"] == "interrupted"
    assert sessions["a"].usage["input_tokens"] == 0
    # The first call past the limit never reached the model.
    assert budget.stopped and budget.spent <= budget.limit
    assert 0 < len(rows) < 50 and not any(r["reserved"] for r in rows)
    assert len(sessions["b"].tree["steps.txt"].splitlines()) == len(rows)
    assert sessions["b"].runs[-1]["status"] == "failed"
    assert "Spending guard" in sessions["b"].trace["index.md"] + json.dumps(
        sessions["b"].runs
    )


@contextmanager
def stand_in(replies):
    """A provider on this machine that speaks the OpenAI chat protocol. A
    reply of None never comes."""
    seen, over = [], threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(
                json.loads(self.rfile.read(int(self.headers["content-length"])))
            )
            reply = replies[len(seen) - 1]
            if reply is None:
                over.wait(60)
                return
            delta, usage = reply
            chunk = {"id": "1", "object": "chat.completion.chunk", "model": "stand-in"}
            done = "tool_calls" if "tool_calls" in delta else "stop"
            events = [
                {**chunk, "choices": [{"index": 0, "delta": delta}]},
                {
                    **chunk,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": done}],
                    **({"usage": usage} if usage else {}),
                },
            ]
            self.send_response(200)
            self.send_header("content-type", "text/event-stream")
            self.end_headers()
            for event in events:
                self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", seen
    finally:
        over.set()
        server.shutdown()
        server.server_close()


@needs_hub
def test_live_path_without_a_provider(tmp_path):
    """The Hub's own client for a live model, pointed at this machine."""
    tokens = {"prompt_tokens": 900, "completion_tokens": 40, "total_tokens": 940}
    replies = []
    for i, step in enumerate(SCRIPT[READER]):
        call = step.tool_calls and step.tool_calls[0]
        delta = (
            {
                "tool_calls": [
                    {
                        "index": 0,
                        "id": f"c{i}",
                        "type": "function",
                        "function": {
                            "name": call.name,
                            "arguments": json.dumps(call.args),
                        },
                    }
                ]
            }
            if call
            else {"content": step.text}
        )
        # The last reply says nothing about its usage.
        replies.append((delta, tokens if call else None))
    budget = Budget(tmp_path / "ledger.json", 1, pretend)
    with stand_in(replies) as (url, seen):
        result = trial(
            tmp_path / "find",
            model="compatible:stand-in",
            provider={"COMPATIBLE_BASE_URL": url},
            budget=budget,
        )
    assert result["correct"] and len(seen) == 3
    assert result["input_tokens"] == 1_800 and result["output_tokens"] == 80
    *reported, silent = load(budget.path)
    assert [r["usd"] for r in reported] == pytest.approx([940 / 1e6] * 2)
    # The reservation covers more than the request could have held.
    assert silent["reserved"] and silent["usd"] > len(json.dumps(seen[-1])) / 1e6


@needs_hub
def test_saved_pages():
    script = {
        "a": [
            shell(
                "curl -s https://news.example/today; curl -s https://news.example/now"
            ),
            says("Read."),
        ]
    }
    pages = {"https://news.example/today": "<h1>Parking vote tabled</h1>"}
    with Hub({"a": {}}, script=script, pages=pages) as hub:
        hub.send("a", "What's in the news?")
        seen = outputs(hub.collect()["a"])
    assert "Parking vote tabled" in seen
    assert [(r["url"][-5:], r["saved"]) for r in hub.requests] == [
        ("today", True),
        ("e/now", False),
    ]


@needs_hub
def test_saved_pages_without_a_body():
    statuses = (204, 205, 304)
    pages = {f"https://news.example/{s}": (s, "text/plain", "") for s in statuses}
    script = {"a": [*(shell(f"curl -si {url}") for url in pages), says("Read.")]}
    with Hub({"a": {}}, script=script, pages=pages) as hub:
        hub.send("a", "Did anything change?")
        seen = outputs(hub.collect()["a"])
    assert [s for s in statuses if f"HTTP/1.1 {s}" in seen] == list(statuses), seen
    assert "exit code" not in seen


@pytest.mark.parametrize("status", [204, 205, 304])
def test_refuses_a_body_its_status_forbids(status):
    with pytest.raises(ValueError, match="can't have a body"):
        Hub({}, script={}, pages={"https://a.example/": (status, "text/plain", "x")})


@needs_hub
def test_clock_wakes_a_session():
    cron = "# home=a since=2026-03-01T00:00Z\n@at 2026-04-01T07:00:00Z ws-wake 'File today'\n"
    script = {"a": [shell("echo filed > today.txt"), says("Filed.")]}
    with Hub({"a": {"cron/file.cron": cron}}, script=script) as hub:
        assert hub.tick(START + timedelta(minutes=30))["fires"] == []
        assert not hub.collect()["a"].runs
        (fire,) = hub.tick(START + timedelta(hours=1))["fires"]
        assert (fire["session"], fire["name"]) == ("a", "file")
        session = hub.collect()["a"]
        assert session.tree["today.txt"] == b"filed\n"
        assert [load_run(r).status for r in session.runs] == ["completed"]
        with pytest.raises(HubError, match="forward"):
            hub.tick(START)


def gone(hub):
    return hub._process.poll() is not None and not Path(hub._folder.name).exists()


@needs_hub
def test_shuts_down_after_failures(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "not-for-the-hub")
    monkeypatch.setenv("SECRET", "not-for-the-hub")
    with pytest.raises(ZeroDivisionError), Hub(SESSIONS, script={}) as hub:
        assert Path(hub._folder.name, "hub").is_dir()
        raise ZeroDivisionError
    assert gone(hub)
    # A model that never answers is given up on, and its call still counts.
    budget = Budget(tmp_path / "ledger.json", 1, pretend)
    with stand_in([None]) as (url, seen):
        provider = {"COMPATIBLE_BASE_URL": url}
        with Hub(
            {"a": {}}, model="compatible:stand-in", provider=provider, budget=budget
        ) as hub:
            assert hub.send("a", "Wait", timeout=2)["timed_out"]
            assert hub.collect()["a"].runs[-1]["status"] == "cancelled"
        assert gone(hub) and len(seen) == 1
    (row,) = load(budget.path)
    assert row["reserved"]
    # The driver can die too.
    with pytest.raises(HubError, match="stopped"), Hub({"a": {}}, script={}) as hub:
        os.kill(hub._process.pid, 9)
        hub.collect()
    assert gone(hub)


@needs_hub
@needs_chromium
def test_runs_code_in_chromium():
    code = "await fs.write('sum.txt', String(20 + 22)); return 42"
    script = {"a": [calls("run_ts", code=code), says("Done.")]}
    with Hub({"a": {}}, script=script, chromium=True) as hub:
        hub.send("a", "Add these")
        assert hub.collect()["a"].tree["sum.txt"] == b"42"
    assert gone(hub)


@needs_hub
def test_seeds_a_history():
    history = [
        ("kit 1.0: it's out", {"lib/a.js": "1", "lib/old.js": "x"}),
        ("kit 1.1: next", {"lib/a.js": "2", "lib/old.js": None}),
        (None, {"lib/a.js": "unfinished"}),
    ]
    commands = [
        "ws-git log kit -n 5",
        "ws-git ls -r kit",
        "ws-git show kit:lib/a.js",
        # Only a worktree shows what came after the last commit it made.
        "ws-git worktree add now kit && cat now/lib/a.js",
        # A file can name an earlier session's commits.
        "cat first",
    ]
    script = {"a": [*map(shell, commands), says("Read.")]}
    start = {"first": "it's {commit:kit:1}\n"}
    with Hub({"kit": ("A kit", history), "a": start}, script=script) as hub:
        hub.send("a", "What does the kit hold?")
        found = hub.collect()
    seen = outputs(found["a"])
    assert seen.index("kit 1.1: next") < seen.index("kit 1.0: it's out")
    assert "old.js" not in seen and seen.index("\n2\n") < seen.index("unfinished")
    assert found["kit"].tree == {"lib/a.js": b"unfinished"}
    first = re.search(r"([0-9a-f]+) kit 1\.0", seen)[1]
    assert f"it's {first}" in seen


@needs_hub
def test_seeds_tags_and_forks():
    kit = [
        ("kit 1.0", {"lib/a.js": "1"}, "kit-1.0"),
        ("kit 1.1", {"lib/a.js": "2"}, "kit-1.1"),
    ]
    old = Fork("Old kit", "kit", 1, [("my own", {"lib/b.js": "mine"})])
    look = [shell("ws-git log kit -n 5"), shell("ws-git log old -n 5"), says("Read.")]
    with Hub({"kit": ("A kit", kit), "old": old, "a": {}}, script={"a": look}) as hub:
        hub.send("a", "How do these differ?")
        found = hub.collect()
    seen = outputs(found["a"])
    assert "(tag: kit-1.1) kit 1.1" in seen and "my own" in seen
    # A fork keeps the files, and its log starts after them, without the tags.
    assert seen.count("kit 1.0") == seen.count("tag: kit-1.0") == 1
    assert found["old"].title == "Old kit" and not found["old"].runs
    assert found["old"].tree == {"lib/a.js": b"1", "lib/b.js": b"mine"}
    assert found["kit"].tree == {"lib/a.js": b"2"}
    late = Fork("Late", "kit", 3, [])
    with pytest.raises(HubError, match="no step 3"):
        Hub({"kit": ("A kit", kit), "late": late}, script={}).__enter__()


@needs_hub
@needs_chromium
def test_tests_apps_and_declines_sites():
    page = "<button>0</button><script>const b = document.querySelector('button'); b.onclick = () => { b.textContent++; }</script>"
    click = [{"click": "button"}, {"read": "button"}]
    script = {
        "a": [
            calls("file_write", path="app/index.html", content=page),
            calls("test_app", actions=[*click, {"screenshot": True}]),
            calls("request_sites", domains=["example.org"], why="to look"),
            says("Done."),
        ]
    }
    with Hub({"a": {}}, script=script, chromium=True) as hub:
        assert not hub.send("a", "Make a counter", timeout=60)["timed_out"]
        seen = outputs(hub.collect()["a"])
        tested = hub.test_app("a", click)
        assert hub.test_app("a", [{"assert": "false"}])["failed"]
    assert "declined example.org" in seen
    assert "read button → 1" in tested["text"] and not tested["failed"]
    assert gone(hub)
