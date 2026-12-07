from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from inkout import Scrubber

openai_types = pytest.importorskip("openai.types.chat")
anthropic_types = pytest.importorskip("anthropic.types")

from anthropic.types import (  # noqa: E402
    Message,
    RawContentBlockDeltaEvent,
    RawContentBlockStopEvent,
    TextBlock,
    TextDelta,
    ToolUseBlock,
)
from openai.types.chat import ChatCompletion, ChatCompletionChunk  # noqa: E402

from inkout.integrations import anthropic as ia  # noqa: E402
from inkout.integrations import openai as io  # noqa: E402
from inkout.integrations.presidio import to_presidio, to_presidio_dicts  # noqa: E402

S = Scrubber(regions=("US", "IN"), plugins=False)


def completion(content: str | None, tool_args: str | None = None) -> ChatCompletion:
    message: dict[str, Any] = {"role": "assistant", "content": content}
    if tool_args is not None:
        message["tool_calls"] = [
            {"id": "c1", "type": "function", "function": {"name": "f", "arguments": tool_args}}
        ]
    return ChatCompletion.model_validate(
        {
            "id": "x",
            "object": "chat.completion",
            "created": 1,
            "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
        }
    )


def chunk(
    content: str | None = None, *, finish: str | None = None, tool: str | None = None
) -> ChatCompletionChunk:
    delta: dict[str, Any] = {"content": content}
    if tool is not None:
        delta["tool_calls"] = [{"index": 0, "id": "c1", "type": "function", "function": {"arguments": tool}}]
    return ChatCompletionChunk.model_validate(
        {
            "id": "x",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": "m",
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish}],
        }
    )


class FakeCompletions:
    def __init__(self, reply: Any) -> None:
        self.reply = reply
        self.seen: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.seen = kwargs
        return self.reply


class FakeClient:
    def __init__(self, reply: Any) -> None:
        self.chat = type("Chat", (), {"completions": FakeCompletions(reply)})()
        self.other = "untouched"


def test_openai_wrap_redacts_request_and_restores_response() -> None:
    client = FakeClient(
        completion("Hello <PERSON_1>? Your SSN <US_SSN_1> is saved.", '{"mail": "<EMAIL_ADDRESS_1>"}')
    )
    wrapped = io.wrap(client, S)
    reply = wrapped.chat.completions.create(
        model="m", messages=[{"role": "user", "content": "SSN 123-45-6789 mail a@example.com"}]
    )
    sent = client.chat.completions.seen["messages"][0]["content"]
    assert sent == "SSN <US_SSN_1> mail <EMAIL_ADDRESS_1>"
    assert reply.choices[0].message.content == "Hello <PERSON_1>? Your SSN 123-45-6789 is saved."
    assert json.loads(reply.choices[0].message.tool_calls[0].function.arguments) == {"mail": "a@example.com"}
    assert wrapped.other == "untouched"


def test_openai_streaming_restores_across_chunk_boundaries() -> None:
    parts = ["Your SSN is <US", "_SSN_", "1> and mail <EMAIL_ADD", "RESS_1>.", "<"]
    stream = [chunk(p) for p in parts] + [chunk(None, finish="stop")]
    client = FakeClient(iter(stream))
    out = io.wrap(client, S).chat.completions.create(
        model="m",
        stream=True,
        messages=[{"role": "user", "content": "SSN 123-45-6789 mail a@example.com"}],
    )
    text = "".join(c.choices[0].delta.content or "" for c in out)
    assert text == "Your SSN is 123-45-6789 and mail a@example.com.<"


def test_openai_streaming_tool_call_arguments_are_json_escaped() -> None:
    vault_in = [{"role": "user", "content": "SSN 123-45-6789"}]
    stream = [chunk(tool='{"ssn": "<US_'), chunk(tool='SSN_1>"}'), chunk(None, finish="tool_calls")]
    out = list(
        io.wrap(FakeClient(iter(stream)), S).chat.completions.create(
            model="m", stream=True, messages=vault_in
        )
    )
    args = "".join(tc.function.arguments for c in out for tc in (c.choices[0].delta.tool_calls or []))
    assert json.loads(args) == {"ssn": "123-45-6789"}


def test_openai_async_client() -> None:
    class AsyncCompletions:
        async def create(self, **kwargs: Any) -> Any:
            return completion("ok <EMAIL_ADDRESS_1>")

    client = type("C", (), {"chat": type("Chat", (), {"completions": AsyncCompletions()})()})()
    wrapped = io.wrap(client, S)
    reply = asyncio.run(
        wrapped.chat.completions.create(model="m", messages=[{"role": "user", "content": "a@example.com"}])
    )
    assert reply.choices[0].message.content == "ok a@example.com"


def anthropic_message(blocks: list[Any]) -> Message:
    return Message(
        id="m",
        type="message",
        role="assistant",
        model="m",
        content=blocks,
        stop_reason="end_turn",
        stop_sequence=None,
        usage={"input_tokens": 1, "output_tokens": 1},
    )


def test_anthropic_wrap_redacts_system_and_restores_blocks() -> None:
    reply = anthropic_message(
        [
            TextBlock(type="text", text="PAN <IN_PAN_1> noted"),
            ToolUseBlock(type="tool_use", id="t", name="n", input={"mail": "<EMAIL_ADDRESS_1>"}),
        ]
    )
    seen: dict[str, Any] = {}

    class Messages:
        def create(self, **kwargs: Any) -> Message:
            seen.update(kwargs)
            return reply

    client = type("A", (), {"messages": Messages()})()
    wrapped = ia.wrap(client, S)
    out = wrapped.messages.create(
        model="m",
        max_tokens=5,
        system="Reply to a@example.com",
        messages=[{"role": "user", "content": "PAN ABCPE1234F"}],
    )
    assert seen["system"] == "Reply to <EMAIL_ADDRESS_1>"
    assert seen["messages"][0]["content"] == "PAN <IN_PAN_1>"
    assert out.content[0].text == "PAN ABCPE1234F noted"
    assert out.content[1].input == {"mail": "a@example.com"}


def test_anthropic_stream_flushes_held_text_at_block_stop() -> None:
    events = [
        RawContentBlockDeltaEvent(
            type="content_block_delta", index=0, delta=TextDelta(type="text_delta", text=t)
        )
        for t in ["Mail <EMAIL_", "ADDRESS_1> ok <"]
    ] + [RawContentBlockStopEvent(type="content_block_stop", index=0)]

    class Messages:
        def create(self, **kwargs: Any) -> Any:
            return iter(events)

    client = type("A", (), {"messages": Messages()})()
    out = ia.wrap(client, S).messages.create(
        model="m",
        max_tokens=5,
        stream=True,
        messages=[{"role": "user", "content": "a@example.com"}],
    )
    text = "".join(e.delta.text for e in out if e.type == "content_block_delta")
    assert text == "Mail a@example.com ok <"


def test_presidio_export() -> None:
    findings = S.find("SSN 123-45-6789 and PAN ABCPE1234F and mobile +91 98765 43210")
    rows = to_presidio_dicts(findings)
    assert {r["entity_type"] for r in rows} == {"US_SSN", "IN_PAN", "PHONE_NUMBER"}
    assert all(0 < r["score"] <= 1 and r["end"] > r["start"] for r in rows)


def test_presidio_results_with_a_stand_in_module(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    import types

    class RecognizerResult:
        def __init__(
            self,
            entity_type: str,
            start: int,
            end: int,
            score: float,
            recognition_metadata: Any = None,
        ) -> None:
            self.entity_type, self.start, self.end, self.score = entity_type, start, end, score

    fake = types.ModuleType("presidio_analyzer")
    fake.RecognizerResult = RecognizerResult  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "presidio_analyzer", fake)
    results = to_presidio(S.find("SSN 123-45-6789"))
    assert results[0].entity_type == "US_SSN"
