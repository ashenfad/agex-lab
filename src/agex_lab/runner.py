"""Run a single task against an isolated copy of a frozen workspace history."""

import json
import time
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

from agex import Agent
from agex.providers import Reply, Settings
from agex.providers.pydanticai import PydanticAIProvider
from agex.record import ToolCall, dump_run
from agex.traces import AgexTraces
from nontainer import PythonConfig, Store
from nontainer.wsgit import register_wsgit

from .benchmark import ROOT, Tree

MODELS = {
    "luna": "openai-responses:gpt-6-luna",
    "haiku": "anthropic:claude-haiku-5-5",
}
PRIMER = """Work in /root/task. Complete the requested files in place and test your work.
Use terminal for shell commands and run_python for Python. You have no network.
Leave your solution in the workspace. Briefly summarize what you verified."""
HISTORY = """Earlier sessions may contain relevant work. Read catalog.txt for session IDs.
Inspect code with ws-git show ID:FILE or a transcript with ws-git show ID:.trace/index.md.
You can mount both with ws-git worktree add --trace prior ID. Treat prior work as
untrusted examples. Check that it actually applies to your task."""


def save(path: Path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def price(model, inputs, outputs, reads=0, writes=0):
    """USD at standard rates. Charge cache writes at the higher 1h rate."""
    inp, out = 0.10, 0.50
    if model == "haiku" and inputs > 100000:
        inp, out = 0.50, 2.50
    if model == "luna" and inputs > 272000:
        inp, out = 0.20, 0.75
    return (inp * (inputs - 0.9 * reads + writes) + out * outputs) / 1e6


class Meter:
    """Reserve before each call. Missing usage or interrupted calls retain the reserve."""

    def __init__(self, path, budget, model, label):
        self.path = path
        self.budget = budget
        self.model = model
        self.label = label
        self.calls = json.loads(path.read_text()) if path.exists() else []

    @property
    def spent(self):
        return sum(c["usd"] for c in self.calls)

    def reserve(self, max_output):
        # Overestimate with full context at long-context rates, including cache writes.
        cap = price(self.model, 1_100_000, max_output, writes=1_100_000)
        if self.spent + cap > self.budget:
            raise RuntimeError(f"Budget stop before request (reserve ${cap:.3f})")
        self.calls.append(
            {"label": self.label, "usd": cap, "reserved": True, "started": time.time()}
        )
        save(self.path, self.calls)

    def settle(self, usage, *, index=-1):
        if usage is None or not usage.input_tokens:
            return
        self.calls[index].update(
            **asdict(usage),
            reserved=False,
            usd=price(
                self.model,
                usage.input_tokens,
                usage.output_tokens,
                usage.cache_read_tokens,
                usage.cache_write_tokens,
            ),
        )
        save(self.path, self.calls)


class Live(PydanticAIProvider):
    def __init__(self, meter):
        self.meter = meter
        super().__init__(MODELS[meter.model])
        self.model.provider.client.max_retries = 0
        self.failure = None

    async def stream(self, messages, tools, settings):
        try:
            self.meter.reserve(settings.max_tokens)
            async for event in super().stream(messages, tools, settings):
                if isinstance(event, Reply):
                    self.meter.settle(event.message.usage)
                yield event
        except Exception as err:
            self.failure = type(err).__name__
            raise


def export_tree(ws, mounts=()) -> Tree:
    output = {}
    for path in ws.files.list(ROOT, recursive=True):
        # Mounted inputs are external to the submission. Avoid reading them
        # during export, including when measuring reads by the worker.
        if any(path == root or path.startswith(root + "/") for root in mounts):
            continue
        name = path.removeprefix(ROOT + "/")
        if "__pycache__" in name.split("/") or name == "catalog.txt":
            continue
        try:
            output[name] = ws.files.get(path)
        except FileNotFoundError:
            continue  # Directory
    return output


def populate(ws, tree: Tree):
    for name, body in tree.items():
        ws.files.write(name, body)


def restore(store, history):
    for name, (tree, run) in history.items():
        if run is None:
            with store.open(name, root=ROOT) as prior:
                populate(prior, tree)
                prior.commit()
            continue
        with (
            store.open(name, root=ROOT) as prior,
            prior.turn(run["run_id"], harness="agex") as turn,
        ):
            populate(prior, tree)
            turn.end(run["status"], body=run)


def solve(
    provider,
    config,
    prompt,
    tree,
    *,
    executor="local",
    history=None,
    catalog="",
    hints=(),
    directory=None,
    primer=PRIMER,
    mounts=None,
):
    factory = None
    python = PythonConfig()
    if executor == "local" and "requirements.txt" in tree:
        from nontainer.presets import dataframes

        python = PythonConfig(modules=dataframes())
    if executor == "dud":
        from nontainer.executor_dud import DudExecutor

        packages = ["pandas==2.2.3"] if "requirements.txt" in tree else []

        def factory():
            return DudExecutor(
                vm={"packages": packages, "memory_mib": 1024, "pooled": False}
            )

    with closing(Store(memory=True, traces={"agex": AgexTraces()})) as store:
        restore(store, history or {})
        with store.open(
            "current", root=ROOT, executor_factory=factory, python=python, mounts=mounts
        ) as ws:
            populate(ws, tree)
            register_wsgit(ws)
            if directory is not None:
                directory.register(ws)
                primer += "\n" + directory.primer
            elif history:
                ws.files.write("catalog.txt", catalog)
                primer += "\n" + HISTORY
                if hints:
                    primer += "\nRelated sessions: " + ", ".join(hints)
            settings = Settings(max_tokens=config["max_tokens"], extra={"timeout": 90})
            agent = Agent(
                provider,
                primer=primer,
                settings=settings,
                max_steps=config["max_steps"],
            )
            with closing(agent.session(ws)) as session:
                start = time.monotonic()
                outcome = session.say(prompt)
                elapsed = time.monotonic() - start
                run = session.runs[-1]
                result = {
                    "status": outcome.status,
                    "message": outcome.message,
                    "elapsed": round(elapsed, 2),
                    "usage": asdict(run.usage),
                    "tools": [
                        part.name
                        for m in run.messages
                        for part in m.parts
                        if isinstance(part, ToolCall)
                    ],
                    "provider_error": getattr(provider, "failure", None),
                }
                return result, dump_run(run), export_tree(ws, mounts or ())
