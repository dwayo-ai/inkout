from __future__ import annotations

import asyncio
from typing import Any

import pytest

pytest.importorskip("litellm")

import litellm

from inkout import Scrubber
from inkout.integrations.litellm import InkoutGuardrail


def run(coro: Any) -> Any:
    return asyncio.run(coro)


def make() -> InkoutGuardrail:
    return InkoutGuardrail(
        Scrubber(regions=["US", "IN"], plugins=False),
        guardrail_name="inkout",
        event_hook="pre_call",
        default_on=True,
    )


def test_request_is_redacted_and_reply_restored_through_real_litellm_types() -> None:
    guard = make()
    data: dict[str, Any] = {
        "model": "gpt-4o",
        "messages": [{"role": "user", "content": "My SSN is 123-45-6789"}],
    }
    data = run(guard.async_pre_call_hook(None, None, data, "completion"))
    assert data["messages"][0]["content"] == "My SSN is <US_SSN_1>"
    # LiteLLM's own mock completion stands in for the provider, which sees only the redacted text
    response = litellm.completion(
        model="gpt-4o", messages=data["messages"], mock_response="Noted <US_SSN_1>, thanks."
    )
    assert "123-45-6789" not in str(data["messages"])
    restored = run(guard.async_post_call_success_hook(data, None, response))
    assert restored.choices[0].message.content == "Noted 123-45-6789, thanks."
    assert not guard._vaults  # the vault is dropped once the reply is restored


def test_streaming_reply_is_restored() -> None:
    guard = make()
    data: dict[str, Any] = {
        "model": "gpt-4o",
        "messages": [{"role": "user", "content": "mail a@example.com"}],
    }
    data = run(guard.async_pre_call_hook(None, None, data, "completion"))
    stream = litellm.completion(
        model="gpt-4o",
        messages=data["messages"],
        mock_response="Sent to <EMAIL_ADDRESS_1> ok",
        stream=True,
    )

    async def source() -> Any:
        for c in stream:
            yield c

    async def collect() -> str:
        out = ""
        async for c in guard.async_post_call_streaming_iterator_hook(None, source(), data):
            out += c.choices[0].delta.content or ""
        return out

    assert run(collect()) == "Sent to a@example.com ok"
    assert not guard._vaults


def test_requests_without_messages_pass_through() -> None:
    guard = make()
    data: dict[str, Any] = {"model": "text-embedding-3-small", "input": [1, 2, 3]}
    assert run(guard.async_pre_call_hook(None, None, data, "embedding")) == data
