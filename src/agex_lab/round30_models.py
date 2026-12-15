"""OpenRouter support for the shared, locked Round 30 spending ledger."""

import asyncio
import fcntl
import math
from dataclasses import asdict, replace
from unittest.mock import patch

from agex.providers import Message, Reply, Settings, pydanticai
from agex.record import Text

from .pilot import load
from .round24 import RESERVE, Budget
from .round27 import MAX_OUTPUT, SPECS, ReviewProvider
from .runner import MODELS, Live, save

ROUTER_ID = "deepseek/deepseek-v4.1-flash-1214"
MODELS30 = {**SPECS, "deepseek": "openrouter:" + ROUTER_ID}
MAX_PRICE = {"prompt": 1, "completion": 2, "request": 0}


class Meter(Budget):
    reported = None

    def settle(self, usage):
        if self.model != "deepseek":
            return super().settle(usage)
        if not usage or not usage.input_tokens:
            raise RuntimeError("No OpenRouter usage")
        charge = self.reported
        if charge is None:
            # No charge supplied. Count all prompt tokens at the routing cap.
            charge = (
                MAX_PRICE["prompt"] * usage.input_tokens
                + MAX_PRICE["completion"] * usage.output_tokens
            ) / 1_000_000
        if not math.isfinite(charge) or not 0 <= charge <= RESERVE:
            raise ValueError("Unexpected OpenRouter charge")
        with self.path.with_suffix(".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            rows = load(self.path)
            row = rows[self.index]
            if not row["reserved"] or row["label"] != self.label:
                raise RuntimeError("Changed ledger")
            row.update(
                usd=charge,
                reserved=False,
                reported=self.reported is not None,
                **asdict(usage),
            )
            self.calls.append(row)
            save(self.path, rows)


class Provider(ReviewProvider):
    async def stream(self, messages, tools, settings):
        if self.meter.model != "deepseek":
            async for event in super().stream(messages, tools, settings):
                yield event
            return
        if len(repr((messages, tools)).encode()) > 140_000:
            raise ValueError("Review context limit")
        settings = replace(
            settings,
            max_tokens=MAX_OUTPUT,
            extra={"timeout": 90, "openrouter_provider": {"max_price": MAX_PRICE}},
        )
        # agex retains token counts but drops Pydantic AI's gateway price.
        # Workers process one reader at a time. Capture it before conversion.
        original = pydanticai.from_response
        self.meter.reported = None

        def capture(response, *args, **kwargs):
            value = response.usage.cost
            if value is not None:
                self.meter.reported = float(value)
            return original(response, *args, **kwargs)

        with patch.object(pydanticai, "from_response", capture):
            async for event in Live.stream(self, messages, tools, settings):
                yield event


async def _probe(base):
    meter = Meter(base, "deepseek", "probe")
    question = Message(
        id="probe",
        role="user",
        parts=(Text(text="Reply only with the integer that is two plus three."),),
    )
    with patch.dict(MODELS, MODELS30):
        async for event in Provider(meter).stream([question], (), Settings()):
            if isinstance(event, Reply):
                print(
                    event.message.model,
                    event.message.text[:40],
                    meter.calls[-1]["usd"],
                    meter.calls[-1]["reported"],
                )


def probe(base):
    base.mkdir(exist_ok=True, parents=True)
    asyncio.run(_probe(base))
