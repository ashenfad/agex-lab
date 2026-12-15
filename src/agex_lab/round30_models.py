"""OpenRouter support for the shared, locked Round 30 spending ledger."""

import asyncio
from dataclasses import asdict, replace
from unittest.mock import patch

from agex.providers import Message, Reply, Settings, pydanticai
from agex.record import Text

from .round24 import Budget
from .round27 import MAX_OUTPUT, SPECS, ReviewProvider
from .runner import MODELS

ROUTER_ID = "deepseek/deepseek-v4.1-flash-1214"
MODELS30 = {**SPECS, "deepseek": "openrouter:" + ROUTER_ID}
MAX_PRICE = {"prompt": 1, "completion": 2, "request": 0}


def _router_cost(inputs, outputs):
    return (
        MAX_PRICE["prompt"] * inputs + MAX_PRICE["completion"] * outputs
    ) / 1_000_000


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
            charge = _router_cost(usage.input_tokens, usage.output_tokens)
        self._settle_charge(
            charge, {**asdict(usage), "reported": self.reported is not None}
        )


class Provider(ReviewProvider):
    def _max_cost(self, inputs):
        if self.meter.model == "deepseek":
            return _router_cost(inputs, MAX_OUTPUT)
        return super()._max_cost(inputs)

    async def stream(self, messages, tools, settings):
        if self.meter.model != "deepseek":
            async for event in super().stream(messages, tools, settings):
                yield event
            return
        settings = replace(
            settings, extra={"openrouter_provider": {"max_price": MAX_PRICE}}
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
            async for event in super().stream(messages, tools, settings):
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
