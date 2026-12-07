"""Drop-in wrapper for the OpenAI SDK: redacts requests, restores responses.

    from openai import OpenAI
    from inkout import Scrubber
    from inkout.integrations.openai import wrap

    client = wrap(OpenAI(), scrubber=Scrubber(regions=["IN"]))
    reply = client.chat.completions.create(model="gpt-5", messages=[...])

Covers ``chat.completions.create`` and the Responses API (``responses.create``) for sync and
async clients, with ``stream=True``, tool calls and JSON arguments. Anything else on the
client passes through untouched.

By default each request gets its own vault. Pass ``vault=`` to ``wrap`` to share one across
requests. You need that with the Responses API's server-side state (``previous_response_id``
or ``conversation``): the provider then remembers placeholders from earlier turns, and only a
shared vault can restore them.
"""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

from inkout.integrations._common import clone, get, put
from inkout.restore import StreamRestorer, restore
from inkout.scrubber import Scrubber
from inkout.vault import Vault


def _restore_message(message: Any, vault: Vault) -> None:
    content = get(message, "content")
    if isinstance(content, str):
        put(message, "content", restore(content, vault))
    for call in get(message, "tool_calls") or []:
        fn = get(call, "function")
        if fn is not None and isinstance(get(fn, "arguments"), str):
            put(fn, "arguments", restore(get(fn, "arguments"), vault, json_escape=True))
    legacy = get(message, "function_call")
    if legacy is not None and isinstance(get(legacy, "arguments"), str):
        put(legacy, "arguments", restore(get(legacy, "arguments"), vault, json_escape=True))


def restore_completion(response: Any, vault: Vault) -> Any:
    for choice in get(response, "choices") or []:
        message = get(choice, "message")
        if message is not None:
            _restore_message(message, vault)
    return response


class _StreamState:
    """Restores one streamed completion chunk by chunk."""

    def __init__(self, vault: Vault) -> None:
        self.vault = vault
        self._text: dict[int, StreamRestorer] = {}
        self._tools: dict[tuple[int, int], StreamRestorer] = {}
        self._last_tool: dict[tuple[int, int], Any] = {}
        self._last: Any = None

    def _restorer(self, table: dict[Any, StreamRestorer], key: Any, escape: bool) -> StreamRestorer:
        if key not in table:
            table[key] = StreamRestorer(self.vault, json_escape=escape)
        return table[key]

    def process(self, chunk: Any) -> Any:
        self._last = chunk
        for choice in get(chunk, "choices") or []:
            index = get(choice, "index", 0)
            delta = get(choice, "delta")
            if delta is None:
                continue
            content = get(delta, "content")
            text_restorer = self._restorer(self._text, index, False)
            if isinstance(content, str):
                content = text_restorer.feed(content)
            for call in get(delta, "tool_calls") or []:
                key = (index, get(call, "index", 0))
                fn = get(call, "function")
                args = get(fn, "arguments") if fn is not None else None
                if isinstance(args, str):
                    put(fn, "arguments", self._restorer(self._tools, key, True).feed(args))
                    self._last_tool[key] = call
            if get(choice, "finish_reason") is not None:
                content = (content or "") + text_restorer.flush()
                self._flush_tools(index, delta)
            if get(delta, "content") is not None or content:
                put(delta, "content", content)
        return chunk

    def _flush_tools(self, index: int, delta: Any) -> None:
        for (choice_index, tool_index), restorer in self._tools.items():
            if choice_index != index:
                continue
            tail = restorer.flush()
            template = self._last_tool.get((choice_index, tool_index))
            if tail and template is not None:
                extra = clone(template)
                put(get(extra, "function"), "arguments", tail)
                calls = list(get(delta, "tool_calls") or [])
                put(delta, "tool_calls", [*calls, extra])

    def finish(self) -> list[Any]:
        """Text still held back when the stream ended without a finish_reason chunk."""
        out: list[Any] = []
        if self._last is None:
            return out
        for index, restorer in self._text.items():
            tail = restorer.flush()
            if not tail:
                continue
            extra = clone(self._last)
            for choice in get(extra, "choices") or []:
                delta = get(choice, "delta")
                put(delta, "content", tail if get(choice, "index", 0) == index else None)
                if delta is not None:
                    put(delta, "tool_calls", None)
                put(choice, "finish_reason", None)
            out.append(extra)
        return out


def restore_stream(stream: Any, vault: Vault) -> Iterator[Any]:
    state = _StreamState(vault)
    for chunk in stream:
        yield state.process(chunk)
    yield from state.finish()


async def restore_astream(stream: Any, vault: Vault) -> AsyncIterator[Any]:
    state = _StreamState(vault)
    async for chunk in stream:
        yield state.process(chunk)
    for extra in state.finish():
        yield extra


# ---------------------------------------------------------------- Responses API


def _restore_output_item(item: Any, vault: Vault) -> None:
    kind = get(item, "type")
    if kind == "message":
        for part in get(item, "content") or []:
            if get(part, "type") == "output_text" and isinstance(get(part, "text"), str):
                put(part, "text", restore(get(part, "text"), vault))
    elif kind == "function_call" and isinstance(get(item, "arguments"), str):
        put(item, "arguments", restore(get(item, "arguments"), vault, json_escape=True))


def restore_response(response: Any, vault: Vault) -> Any:
    """Restore a Responses API ``Response`` (``output_text`` is derived from ``output``)."""
    for item in get(response, "output") or []:
        _restore_output_item(item, vault)
    return response


class _ResponsesStreamState:
    """Restores a Responses API event stream. Text deltas are keyed by output item and content
    part; whatever is held back at the end of a part is flushed just before its ``done``."""

    def __init__(self, vault: Vault) -> None:
        self.vault = vault
        self._restorers: dict[tuple[str, int, int], StreamRestorer] = {}
        self._last: dict[tuple[str, int, int], Any] = {}

    def _restorer(self, key: tuple[str, int, int], escape: bool) -> StreamRestorer:
        if key not in self._restorers:
            self._restorers[key] = StreamRestorer(self.vault, json_escape=escape)
        return self._restorers[key]

    def process(self, event: Any) -> list[Any]:
        kind = get(event, "type") or ""
        key_text = ("text", get(event, "output_index", 0), get(event, "content_index", 0))
        key_args = ("args", get(event, "output_index", 0), 0)
        out: list[Any] = [event]
        if kind == "response.output_text.delta" and isinstance(get(event, "delta"), str):
            put(event, "delta", self._restorer(key_text, False).feed(get(event, "delta")))
            self._last[key_text] = event
        elif kind == "response.function_call_arguments.delta" and isinstance(get(event, "delta"), str):
            put(event, "delta", self._restorer(key_args, True).feed(get(event, "delta")))
            self._last[key_args] = event
        elif kind in ("response.output_text.done", "response.function_call_arguments.done"):
            is_text = kind.endswith("text.done")
            key = key_text if is_text else key_args
            restorer = self._restorers.pop(key, None)
            template = self._last.pop(key, None)
            tail = restorer.flush() if restorer is not None else ""
            if tail and template is not None:
                extra = clone(template)
                put(extra, "delta", tail)
                out = [extra, event]
            field = "text" if is_text else "arguments"
            if isinstance(get(event, field), str):
                put(event, field, restore(get(event, field), self.vault, json_escape=not is_text))
        else:
            self._restore_nested(event)
        return out

    def _restore_nested(self, event: Any) -> None:
        response = get(event, "response")
        if response is not None and get(response, "output"):
            restore_response(response, self.vault)
        item = get(event, "item")
        if item is not None:
            _restore_output_item(item, self.vault)
        part = get(event, "part")
        if part is not None and get(part, "type") == "output_text" and isinstance(get(part, "text"), str):
            put(part, "text", restore(get(part, "text"), self.vault))


def restore_response_stream(stream: Any, vault: Vault) -> Iterator[Any]:
    state = _ResponsesStreamState(vault)
    for event in stream:
        yield from state.process(event)


async def restore_response_astream(stream: Any, vault: Vault) -> AsyncIterator[Any]:
    state = _ResponsesStreamState(vault)
    async for event in stream:
        for out in state.process(event):
            yield out


# ---------------------------------------------------------------- the wrapper


class _Resource:
    def __init__(self, target: Any, scrubber: Scrubber, path: tuple[str, ...], vault: Vault | None) -> None:
        self._target = target
        self._scrubber = scrubber
        self._path = path
        self._shared_vault = vault

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._target, name)
        path = (*self._path, name)
        if path == ("chat", "completions", "create"):
            return self._wrap(attr, ("messages",), restore_completion, restore_stream, restore_astream)
        if path == ("responses", "create"):
            return self._wrap(
                attr,
                ("input", "instructions"),
                restore_response,
                restore_response_stream,
                restore_response_astream,
            )
        if path in (("chat",), ("chat", "completions"), ("responses",)):
            return _Resource(attr, self._scrubber, path, self._shared_vault)
        return attr

    def _prepare(self, kwargs: dict[str, Any], fields: tuple[str, ...]) -> Vault:
        scrubber = self._scrubber
        vault = self._shared_vault if self._shared_vault is not None else scrubber.new_vault()
        payload = {f: kwargs[f] for f in fields if kwargs.get(f) is not None and not _is_omitted(kwargs[f])}
        if payload:  # one pass, so a look-alike anywhere is reserved before any numbering
            done = scrubber.redact_messages_full(payload, vault).value
            kwargs.update(done)
        return vault

    def _wrap(
        self,
        create: Callable[..., Any],
        fields: tuple[str, ...],
        restore_one: Callable[[Any, Vault], Any],
        restore_sync: Callable[[Any, Vault], Iterator[Any]],
        restore_async: Callable[[Any, Vault], AsyncIterator[Any]],
    ) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(create):

            async def acreate(*args: Any, **kwargs: Any) -> Any:
                vault = self._prepare(kwargs, fields)
                response = await create(*args, **kwargs)
                if kwargs.get("stream"):
                    return restore_async(response, vault)
                return restore_one(response, vault)

            return acreate

        def sync_create(*args: Any, **kwargs: Any) -> Any:
            vault = self._prepare(kwargs, fields)
            response = create(*args, **kwargs)
            if kwargs.get("stream"):
                return restore_sync(response, vault)
            return restore_one(response, vault)

        return sync_create


def _is_omitted(value: Any) -> bool:
    return type(value).__name__ in ("NotGiven", "Omit")


class _Client(_Resource):
    def __init__(self, client: Any, scrubber: Scrubber, vault: Vault | None) -> None:
        super().__init__(client, scrubber, (), vault)


def wrap(client: Any, scrubber: Scrubber | None = None, *, vault: Vault | None = None) -> Any:
    """Wrap an OpenAI client so ``chat.completions.create`` and ``responses.create`` are
    scrubbed and restored. Pass ``vault`` to share one vault across requests."""
    return _Client(client, scrubber if scrubber is not None else Scrubber(), vault)
