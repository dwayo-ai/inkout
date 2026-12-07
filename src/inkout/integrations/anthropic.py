"""Drop-in wrapper for the Anthropic SDK: redacts requests, restores responses.

    from anthropic import Anthropic
    from inkout import Scrubber
    from inkout.integrations.anthropic import wrap

    client = wrap(Anthropic(), scrubber=Scrubber(regions=["US"]))
    reply = client.messages.create(model="claude-sonnet-5-5", max_tokens=512, messages=[...])

Covers ``messages.create`` and the ``messages.stream()`` helper for sync and async clients,
including ``system`` prompts, tool use blocks and ``stream=True``. Anything else on the
client passes through untouched.

By default each request gets its own vault. Pass ``vault=`` to ``wrap`` to share one across
requests (needed when the provider keeps conversation state for you, because replies can then
mention placeholders from earlier turns).
"""

from __future__ import annotations

import inspect
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

from inkout.integrations._common import clone, get, put
from inkout.restore import StreamRestorer, restore, restore_json
from inkout.scrubber import Scrubber
from inkout.vault import Vault


def restore_message(response: Any, vault: Vault) -> Any:
    for block in get(response, "content") or []:
        kind = get(block, "type")
        if kind == "text" and isinstance(get(block, "text"), str):
            put(block, "text", restore(get(block, "text"), vault))
        elif kind == "tool_use" and get(block, "input") is not None:
            put(block, "input", restore_json(get(block, "input"), vault))
    return response


class _StreamState:
    def __init__(self, vault: Vault) -> None:
        self.vault = vault
        self._restorers: dict[int, StreamRestorer] = {}
        self._last_delta: dict[int, Any] = {}

    def process(self, event: Any) -> list[Any]:
        kind = get(event, "type")
        index = get(event, "index", 0)
        if kind == "content_block_delta":
            delta = get(event, "delta")
            dtype = get(delta, "type")
            field = {"text_delta": "text", "input_json_delta": "partial_json"}.get(dtype)
            if field is not None and isinstance(get(delta, field), str):
                if index not in self._restorers:
                    self._restorers[index] = StreamRestorer(
                        self.vault, json_escape=dtype == "input_json_delta"
                    )
                put(delta, field, self._restorers[index].feed(get(delta, field)))
                self._last_delta[index] = event
        elif kind == "content_block_stop":
            restorer = self._restorers.pop(index, None)
            template = self._last_delta.pop(index, None)
            tail = restorer.flush() if restorer is not None else ""
            if tail and template is not None:
                extra = clone(template)
                delta = get(extra, "delta")
                put(delta, "text" if get(delta, "type") == "text_delta" else "partial_json", tail)
                return [extra, event]
        return [event]


def restore_stream(stream: Any, vault: Vault) -> Iterator[Any]:
    state = _StreamState(vault)
    for event in stream:
        yield from state.process(event)


async def restore_astream(stream: Any, vault: Vault) -> AsyncIterator[Any]:
    state = _StreamState(vault)
    async for event in stream:
        for out in state.process(event):
            yield out


class _StreamProxy:
    """What ``with client.messages.stream(...) as stream`` gives you, with text restored.

    Iterating yields the raw stream events (like ``create(stream=True)``), not the SDK's
    extra helper events. ``text_stream``, ``get_final_text`` and ``get_final_message`` work
    as in the SDK, with real values restored. Anything else passes through unrestored.
    """

    _HELPER_EVENTS = frozenset({"text", "input_json", "citation", "thinking", "signature"})

    def __init__(self, inner: Any, vault: Vault) -> None:
        self._inner = inner
        self._vault = vault
        self._state = _StreamState(vault)

    def _events(self) -> Iterator[Any]:
        for event in self._inner:
            if get(event, "type") in self._HELPER_EVENTS:
                continue
            for out in self._state.process(event):
                yield _restore_event_payload(out, self._vault)

    def __iter__(self) -> Iterator[Any]:
        return self._events()

    @property
    def text_stream(self) -> Iterator[str]:
        for event in self._events():
            if (
                get(event, "type") == "content_block_delta"
                and get(get(event, "delta"), "type") == "text_delta"
            ):
                yield get(get(event, "delta"), "text")

    def get_final_message(self) -> Any:
        return restore_message(self._inner.get_final_message(), self._vault)

    def get_final_text(self) -> str:
        message = self.get_final_message()
        return "".join(get(b, "text", "") for b in get(message, "content") or [] if get(b, "type") == "text")

    def until_done(self) -> None:
        self._inner.until_done()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


class _AsyncStreamProxy:
    _HELPER_EVENTS = _StreamProxy._HELPER_EVENTS

    def __init__(self, inner: Any, vault: Vault) -> None:
        self._inner = inner
        self._vault = vault
        self._state = _StreamState(vault)

    async def _events(self) -> AsyncIterator[Any]:
        async for event in self._inner:
            if get(event, "type") in self._HELPER_EVENTS:
                continue
            for out in self._state.process(event):
                yield _restore_event_payload(out, self._vault)

    def __aiter__(self) -> AsyncIterator[Any]:
        return self._events()

    @property
    def text_stream(self) -> AsyncIterator[str]:
        return self._text()

    async def _text(self) -> AsyncIterator[str]:
        async for event in self._events():
            if (
                get(event, "type") == "content_block_delta"
                and get(get(event, "delta"), "type") == "text_delta"
            ):
                yield get(get(event, "delta"), "text")

    async def get_final_message(self) -> Any:
        return restore_message(await self._inner.get_final_message(), self._vault)

    async def get_final_text(self) -> str:
        message = await self.get_final_message()
        return "".join(get(b, "text", "") for b in get(message, "content") or [] if get(b, "type") == "text")

    async def until_done(self) -> None:
        await self._inner.until_done()

    def __getattr__(self, name: str) -> Any:
        return getattr(self._inner, name)


def _restore_event_payload(event: Any, vault: Vault) -> Any:
    """Restore the finished block or message some stream events carry."""
    block = get(event, "content_block")
    if block is not None and get(event, "type") == "content_block_stop":
        restore_message({"content": [block]}, vault)
    message = get(event, "message")
    if message is not None and get(event, "type") == "message_stop":
        restore_message(message, vault)
    return event


class _StreamManager:
    def __init__(self, manager: Any, vault: Vault) -> None:
        self._manager = manager
        self._vault = vault

    def __enter__(self) -> _StreamProxy:
        return _StreamProxy(self._manager.__enter__(), self._vault)

    def __exit__(self, *exc: Any) -> Any:
        return self._manager.__exit__(*exc)


class _AsyncStreamManager:
    def __init__(self, manager: Any, vault: Vault) -> None:
        self._manager = manager
        self._vault = vault

    async def __aenter__(self) -> _AsyncStreamProxy:
        return _AsyncStreamProxy(await self._manager.__aenter__(), self._vault)

    async def __aexit__(self, *exc: Any) -> Any:
        return await self._manager.__aexit__(*exc)


class _Resource:
    def __init__(self, target: Any, scrubber: Scrubber, path: tuple[str, ...], vault: Vault | None) -> None:
        self._target = target
        self._scrubber = scrubber
        self._path = path
        self._shared_vault = vault

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._target, name)
        path = (*self._path, name)
        if path == ("messages", "create"):
            return self._wrap_create(attr)
        if path == ("messages", "stream"):
            return self._wrap_stream(attr)
        if path == ("messages",):
            return _Resource(attr, self._scrubber, path, self._shared_vault)
        return attr

    def _prepare(self, kwargs: dict[str, Any]) -> Vault:
        scrubber = self._scrubber
        vault = self._shared_vault if self._shared_vault is not None else scrubber.new_vault()
        payload: dict[str, Any] = {}
        if "messages" in kwargs:
            payload["messages"] = kwargs["messages"]
        if kwargs.get("system") is not None and not _is_omitted(kwargs["system"]):
            payload["system"] = kwargs["system"]
        if payload:  # one pass, so a look-alike anywhere is reserved before any numbering
            done = scrubber.redact_messages_full(payload, vault).value
            for key in payload:
                kwargs[key] = done[key]
        return vault

    def _wrap_create(self, create: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(create):

            async def acreate(*args: Any, **kwargs: Any) -> Any:
                vault = self._prepare(kwargs)
                response = await create(*args, **kwargs)
                if kwargs.get("stream"):
                    return restore_astream(response, vault)
                return restore_message(response, vault)

            return acreate

        def sync_create(*args: Any, **kwargs: Any) -> Any:
            vault = self._prepare(kwargs)
            response = create(*args, **kwargs)
            if kwargs.get("stream"):
                return restore_stream(response, vault)
            return restore_message(response, vault)

        return sync_create

    def _wrap_stream(self, stream: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            vault = self._prepare(kwargs)
            manager = stream(*args, **kwargs)
            if hasattr(manager, "__aenter__"):
                return _AsyncStreamManager(manager, vault)
            return _StreamManager(manager, vault)

        return wrapped


def _is_omitted(value: Any) -> bool:
    return type(value).__name__ in ("NotGiven", "Omit")


class _Client(_Resource):
    def __init__(self, client: Any, scrubber: Scrubber, vault: Vault | None) -> None:
        super().__init__(client, scrubber, (), vault)


def wrap(client: Any, scrubber: Scrubber | None = None, *, vault: Vault | None = None) -> Any:
    """Wrap an Anthropic client so ``messages.create`` and ``messages.stream`` are scrubbed
    and restored. Pass ``vault`` to share one vault across requests."""
    return _Client(client, scrubber if scrubber is not None else Scrubber(), vault)
