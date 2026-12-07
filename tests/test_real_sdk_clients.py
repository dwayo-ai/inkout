"""The wrappers against the real OpenAI and Anthropic SDK clients, talking HTTP to a local
fake provider. The provider records what it receives, so each test checks both directions:
no personal data leaves the process, and the caller still gets it back."""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

import pytest

openai = pytest.importorskip("openai")
anthropic = pytest.importorskip("anthropic")

from inkout import Scrubber, Vault  # noqa: E402
from inkout.integrations import anthropic as ia  # noqa: E402
from inkout.integrations import openai as io  # noqa: E402

S = Scrubber(regions=("US", "IN"), plugins=False)
RECEIVED: list[dict[str, Any]] = []


def reply_for(body: dict[str, Any]) -> str:
    if "messages" in body:
        last = body["messages"][-1]["content"]
    else:  # Responses API
        given = body["input"]
        last = given if isinstance(given, str) else given[-1]["content"]
    if isinstance(last, list):
        last = " ".join(p.get("text", "") for p in last)
    if "recall" in last:
        return "Earlier: <US_SSN_1>."
    found = re.findall(r"<[A-Z_]+_\d+>", last)
    return ("Noted: " + ", ".join(found) + ".") if found else "Nothing sensitive."


def pieces(text: str) -> list[str]:
    return [text[i : i + 4] for i in range(0, len(text), 4)]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        pass

    def _send(self, payload: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("content-type", content_type)
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        RECEIVED.append(body)
        text = reply_for(body)
        if self.path.endswith("/chat/completions"):
            self._openai(body, text)
        elif self.path.endswith("/responses"):
            self._responses(body, text)
        else:
            self._anthropic(body, text)

    def _openai(self, body: dict[str, Any], text: str) -> None:
        base = {"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "m"}
        if body.get("stream"):
            out = ""
            for p in pieces(text):
                out += (
                    "data: "
                    + json.dumps(
                        {**base, "choices": [{"index": 0, "delta": {"content": p}, "finish_reason": None}]}
                    )
                    + "\n\n"
                )
            out += (
                "data: "
                + json.dumps({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
                + "\n\ndata: [DONE]\n\n"
            )
            self._send(out.encode(), "text/event-stream")
            return
        message = {"role": "assistant", "content": text}
        payload = {
            "id": "c",
            "object": "chat.completion",
            "created": 1,
            "model": "m",
            "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
        }
        self._send(json.dumps(payload).encode(), "application/json")

    def _responses(self, body: dict[str, Any], text: str) -> None:
        item = {
            "type": "message",
            "id": "msg_1",
            "status": "completed",
            "role": "assistant",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        }
        done = {
            "id": "resp_1",
            "object": "response",
            "created_at": 1,
            "model": "m",
            "status": "completed",
            "output": [item],
            "parallel_tool_calls": True,
            "tool_choice": "auto",
            "tools": [],
        }
        if not body.get("stream"):
            self._send(json.dumps(done).encode(), "application/json")
            return
        started = {**done, "status": "in_progress", "output": []}
        events: list[tuple[str, dict[str, Any]]] = [
            ("response.created", {"type": "response.created", "response": started}),
            (
                "response.output_item.added",
                {
                    "type": "response.output_item.added",
                    "output_index": 0,
                    "item": {**item, "status": "in_progress", "content": []},
                },
            ),
            (
                "response.content_part.added",
                {
                    "type": "response.content_part.added",
                    "item_id": "msg_1",
                    "output_index": 0,
                    "content_index": 0,
                    "part": {"type": "output_text", "text": "", "annotations": []},
                },
            ),
        ]
        events += [
            (
                "response.output_text.delta",
                {
                    "type": "response.output_text.delta",
                    "item_id": "msg_1",
                    "output_index": 0,
                    "content_index": 0,
                    "delta": p,
                },
            )
            for p in pieces(text)
        ]
        events += [
            (
                "response.output_text.done",
                {
                    "type": "response.output_text.done",
                    "item_id": "msg_1",
                    "output_index": 0,
                    "content_index": 0,
                    "text": text,
                },
            ),
            (
                "response.content_part.done",
                {
                    "type": "response.content_part.done",
                    "item_id": "msg_1",
                    "output_index": 0,
                    "content_index": 0,
                    "part": item["content"][0],
                },
            ),
            (
                "response.output_item.done",
                {"type": "response.output_item.done", "output_index": 0, "item": item},
            ),
            ("response.completed", {"type": "response.completed", "response": done}),
        ]
        out = "".join(
            f"event: {n}\ndata: {json.dumps({**d, 'sequence_number': i})}\n\n"
            for i, (n, d) in enumerate(events)
        )
        self._send(out.encode(), "text/event-stream")

    def _anthropic(self, body: dict[str, Any], text: str) -> None:
        usage = {"input_tokens": 1, "output_tokens": 1}
        msg = {
            "id": "m",
            "type": "message",
            "role": "assistant",
            "model": "c",
            "stop_reason": None,
            "stop_sequence": None,
            "usage": usage,
        }
        if body.get("stream"):
            events = [
                ("message_start", {"type": "message_start", "message": {**msg, "content": []}}),
                (
                    "content_block_start",
                    {
                        "type": "content_block_start",
                        "index": 0,
                        "content_block": {"type": "text", "text": ""},
                    },
                ),
            ]
            events += [
                (
                    "content_block_delta",
                    {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": p}},
                )
                for p in pieces(text)
            ]
            events += [
                ("content_block_stop", {"type": "content_block_stop", "index": 0}),
                (
                    "message_delta",
                    {
                        "type": "message_delta",
                        "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                        "usage": {"output_tokens": 5},
                    },
                ),
                ("message_stop", {"type": "message_stop"}),
            ]
            out = "".join(f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in events)
            self._send(out.encode(), "text/event-stream")
            return
        payload = {**msg, "content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}
        self._send(json.dumps(payload).encode(), "application/json")


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


PROMPT = "My SSN is 123-45-6789 and my PAN is ABCPE1234F"


def test_openai_sdk_non_streaming(server: str) -> None:
    RECEIVED.clear()
    client = io.wrap(openai.OpenAI(base_url=server + "/v1", api_key="k"), S)
    reply = client.chat.completions.create(model="m", messages=[{"role": "user", "content": PROMPT}])
    assert "123-45-6789" not in json.dumps(RECEIVED) and "ABCPE1234F" not in json.dumps(RECEIVED)
    assert reply.choices[0].message.content == "Noted: 123-45-6789, ABCPE1234F."


def test_openai_sdk_streaming(server: str) -> None:
    RECEIVED.clear()
    client = io.wrap(openai.OpenAI(base_url=server + "/v1", api_key="k"), S)
    stream = client.chat.completions.create(
        model="m", stream=True, messages=[{"role": "user", "content": PROMPT}]
    )
    text = "".join(c.choices[0].delta.content or "" for c in stream if c.choices)
    assert "123-45-6789" not in json.dumps(RECEIVED)
    assert text == "Noted: 123-45-6789, ABCPE1234F."


def test_anthropic_sdk_non_streaming(server: str) -> None:
    RECEIVED.clear()
    client = ia.wrap(anthropic.Anthropic(base_url=server, api_key="k"), S)
    reply = client.messages.create(model="c", max_tokens=50, messages=[{"role": "user", "content": PROMPT}])
    assert "123-45-6789" not in json.dumps(RECEIVED)
    assert reply.content[0].text == "Noted: 123-45-6789, ABCPE1234F."


def test_anthropic_sdk_streaming(server: str) -> None:
    RECEIVED.clear()
    client = ia.wrap(anthropic.Anthropic(base_url=server, api_key="k"), S)
    stream = client.messages.create(
        model="c", max_tokens=50, stream=True, messages=[{"role": "user", "content": PROMPT}]
    )
    text = "".join(e.delta.text for e in stream if e.type == "content_block_delta")
    assert "ABCPE1234F" not in json.dumps(RECEIVED)
    assert text == "Noted: 123-45-6789, ABCPE1234F."


def test_openai_responses_api_non_streaming(server: str) -> None:
    RECEIVED.clear()
    client = io.wrap(openai.OpenAI(base_url=server + "/v1", api_key="k"), S)
    reply = client.responses.create(
        model="m", instructions="Reply to a@example.com", input=[{"role": "user", "content": PROMPT}]
    )
    sent = json.dumps(RECEIVED)
    assert "123-45-6789" not in sent and "ABCPE1234F" not in sent and "a@example.com" not in sent
    assert reply.output[0].content[0].text == "Noted: 123-45-6789, ABCPE1234F."
    assert reply.output_text == "Noted: 123-45-6789, ABCPE1234F."


def test_openai_responses_api_string_input_and_streaming(server: str) -> None:
    RECEIVED.clear()
    client = io.wrap(openai.OpenAI(base_url=server + "/v1", api_key="k"), S)
    events = list(client.responses.create(model="m", input=PROMPT, stream=True))
    assert "123-45-6789" not in json.dumps(RECEIVED)
    deltas = "".join(e.delta for e in events if e.type == "response.output_text.delta")
    done = next(e for e in events if e.type == "response.output_text.done")
    completed = next(e for e in events if e.type == "response.completed")
    assert deltas == "Noted: 123-45-6789, ABCPE1234F."
    assert done.text == "Noted: 123-45-6789, ABCPE1234F."
    assert completed.response.output_text == "Noted: 123-45-6789, ABCPE1234F."


def test_responses_function_call_arguments_are_json_escaped() -> None:
    vault = Vault()
    vault.put("PERSON", 'Ann "Q" Lee')
    item = {"type": "function_call", "name": "f", "call_id": "c", "arguments": '{"who": "<PERSON_1>"}'}
    io.restore_response({"output": [item]}, vault)
    assert json.loads(item["arguments"]) == {"who": 'Ann "Q" Lee'}


def test_shared_vault_restores_placeholders_from_earlier_turns(server: str) -> None:
    RECEIVED.clear()
    shared = Vault()
    client = io.wrap(openai.OpenAI(base_url=server + "/v1", api_key="k"), S, vault=shared)
    client.chat.completions.create(model="m", messages=[{"role": "user", "content": "SSN 123-45-6789"}])
    again = client.chat.completions.create(
        model="m", messages=[{"role": "user", "content": "please recall it"}]
    )
    assert again.choices[0].message.content == "Earlier: 123-45-6789."
    per_request = io.wrap(openai.OpenAI(base_url=server + "/v1", api_key="k"), S)
    lost = per_request.chat.completions.create(
        model="m", messages=[{"role": "user", "content": "please recall it"}]
    )
    assert (
        lost.choices[0].message.content == "Earlier: <US_SSN_1>."
    )  # a fresh vault knows nothing about turn one


def test_anthropic_messages_stream_helper(server: str) -> None:
    RECEIVED.clear()
    client = ia.wrap(anthropic.Anthropic(base_url=server, api_key="k"), S)
    with client.messages.stream(
        model="c",
        max_tokens=50,
        system="Reply to a@example.com",
        messages=[{"role": "user", "content": PROMPT}],
    ) as stream:
        text = "".join(stream.text_stream)
        final = stream.get_final_message()
    assert "123-45-6789" not in json.dumps(RECEIVED) and "a@example.com" not in json.dumps(RECEIVED)
    assert text == "Noted: 123-45-6789, ABCPE1234F."
    assert final.content[0].text == "Noted: 123-45-6789, ABCPE1234F."


def test_anthropic_messages_stream_event_iteration_and_final_text(server: str) -> None:
    client = ia.wrap(anthropic.Anthropic(base_url=server, api_key="k"), S)
    with client.messages.stream(
        model="c", max_tokens=50, messages=[{"role": "user", "content": PROMPT}]
    ) as stream:
        kinds = [e.type for e in stream]
        assert "text" not in kinds  # only raw stream events come through
        assert stream.get_final_text() == "Noted: 123-45-6789, ABCPE1234F."


def test_anthropic_async_stream_helper(server: str) -> None:
    import asyncio

    async def run() -> tuple[str, str]:
        client = ia.wrap(anthropic.AsyncAnthropic(base_url=server, api_key="k"), S)
        async with client.messages.stream(
            model="c", max_tokens=50, messages=[{"role": "user", "content": PROMPT}]
        ) as stream:
            text = "".join([t async for t in stream.text_stream])
            final = await stream.get_final_text()
        return text, final

    text, final = asyncio.run(run())
    assert text == final == "Noted: 123-45-6789, ABCPE1234F."
