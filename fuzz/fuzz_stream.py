"""Fuzz the streamed chat answers, from raw bytes to chat log deltas."""

from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING, Any, Self

import atheris
from values import mutate

with atheris.instrument_imports(include=["custom_components.blade"]):
    from custom_components.blade.api import BladeClient, BladeError
    from custom_components.blade.entity import transform_stream

from homeassistant.exceptions import HomeAssistantError

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator

CALL = {
    "index": 0,
    "id": "c1",
    "function": {"name": "act", "arguments": '{"room": "salon"}'},
}
SAMPLE = [
    {"choices": [{"delta": {"role": "assistant", "content": "Hi"}}]},
    {"choices": [{"delta": {"reasoning": "hm", "tool_calls": [CALL]}}]},
    {"web_search": {"status": "done", "searches": 1, "price_per_search": 0.01}},
    {
        "choices": [{"delta": {}, "finish_reason": "stop"}],
        "usage": {
            "prompt_tokens": 1,
            "completion_tokens": 2,
            "prompt_tokens_details": {"cached_tokens": 1},
        },
    },
    {"error": {"code": "overloaded", "message": "busy"}},
]


class FakeResponse:
    """An HTTP response whose body is the fuzzer's."""

    def __init__(self, lines: list[bytes]) -> None:
        """Keep the body lines."""
        self.content = self._iterate(lines)

    @staticmethod
    async def _iterate(lines: list[bytes]) -> AsyncGenerator[bytes]:
        for line in lines:
            yield line

    async def __aenter__(self) -> Self:
        """Open the response."""
        return self

    async def __aexit__(self, *_: object) -> None:
        """Close the response."""


class FakeClient(BladeClient):
    """A client answering with the fuzzer's body, without network."""

    def __init__(self, lines: list[bytes]) -> None:
        """Keep the body lines."""
        self._lines = lines

    async def _request(self, *_: Any, **__: Any) -> Any:
        return FakeResponse(self._lines)


async def read(lines: list[bytes]) -> None:
    """Consume the whole stream and check what reaches the chat log."""
    async for delta in transform_stream(FakeClient(lines).chat_stream({})):
        assert isinstance(delta.get("content", ""), str)
        assert isinstance(delta.get("thinking_content", ""), str)
        for call in delta.get("tool_calls") or ():
            assert isinstance(call.tool_name, str)
            assert isinstance(call.tool_args, dict)


def fuzz(raw: bytes) -> None:
    """Only the errors the chat loop handles may come out."""
    data = atheris.FuzzedDataProvider(raw)
    if data.ConsumeBool():
        events = mutate(data, SAMPLE)
        lines = [
            f"data: {json.dumps(event)}\n".encode()
            for event in (events if isinstance(events, list) else [events])
        ]
    else:
        body = data.ConsumeBytes(data.remaining_bytes())
        lines = [b"data: " + line for line in body.splitlines()]
    coroutine = read(lines)
    try:
        coroutine.send(None)  # nothing waits for real, so no event loop is needed
    except StopIteration, BladeError, HomeAssistantError:
        return
    raise AssertionError("the stream waited for something")


if __name__ == "__main__":
    atheris.Setup(sys.argv, fuzz)
    atheris.Fuzz()
