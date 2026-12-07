"""LiteLLM proxy guardrail: scrub requests before they reach any provider, restore replies.

Save as ``inkout_guardrail.py`` next to your proxy config:

    from inkout.integrations.litellm import InkoutGuardrail

    class Guardrail(InkoutGuardrail):
        def __init__(self, **kwargs):
            super().__init__(regions=["IN", "EU"], profile="dpdp", **kwargs)

and register it in ``config.yaml``:

    guardrails:
      - guardrail_name: inkout
        litellm_params:
          guardrail: inkout_guardrail.Guardrail
          mode: [pre_call, post_call]
          default_on: true

Needs ``pip install 'inkout[litellm]'``. Chat completions and Anthropic-format messages are
covered, streaming included. The vault lives in this process's memory for the length of one
request and is dropped when the response (or an error) comes back.
"""

from __future__ import annotations

import uuid
from collections import OrderedDict
from collections.abc import AsyncGenerator
from typing import Any

from inkout.integrations import anthropic as _anthropic
from inkout.integrations import openai as _openai
from inkout.scrubber import Scrubber
from inkout.vault import Vault

try:
    from litellm.integrations.custom_guardrail import CustomGuardrail
except ImportError as exc:  # pragma: no cover - depends on the environment
    raise ImportError("this guardrail needs LiteLLM: pip install 'inkout[litellm]'") from exc

_MAX_PENDING = 10_000


class InkoutGuardrail(CustomGuardrail):  # type: ignore[misc,unused-ignore]
    def __init__(
        self,
        scrubber: Scrubber | None = None,
        *,
        regions: tuple[str, ...] | list[str] = ("US", "EU", "IN"),
        profile: str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.scrubber = scrubber if scrubber is not None else Scrubber(regions=regions, profile=profile)
        self._vaults: OrderedDict[str, Vault] = OrderedDict()

    # -- bookkeeping

    def _remember(self, data: dict[str, Any], vault: Vault) -> None:
        tag = uuid.uuid4().hex
        data.setdefault("metadata", {})["inkout_id"] = tag
        self._vaults[tag] = vault
        while len(self._vaults) > _MAX_PENDING:
            self._vaults.popitem(last=False)

    def _tag(self, data: dict[str, Any]) -> str | None:
        meta = data.get("metadata") if isinstance(data, dict) else None
        tag = meta.get("inkout_id") if isinstance(meta, dict) else None
        return tag if isinstance(tag, str) else None

    def _vault_for(self, data: dict[str, Any], *, keep: bool = False) -> Vault | None:
        tag = self._tag(data)
        if tag is None:
            return None
        return self._vaults.get(tag) if keep else self._vaults.pop(tag, None)

    # -- hooks

    async def async_pre_call_hook(
        self, user_api_key_dict: Any, cache: Any, data: dict[str, Any], call_type: Any
    ) -> dict[str, Any]:
        vault = self.scrubber.new_vault()
        touched = False
        if "messages" in data:
            data["messages"], _ = self.scrubber.redact_messages(data["messages"], vault)
            touched = True
        if data.get("system") is not None:  # Anthropic-format requests
            data["system"] = self.scrubber.redact_messages_full(data["system"], vault).value
            touched = True
        if data.get("input") is not None and not _looks_numeric(data["input"]):
            data["input"] = self.scrubber.redact_messages_full(data["input"], vault).value
            touched = True
        if touched:
            self._remember(data, vault)
        return data

    async def async_post_call_success_hook(
        self, data: dict[str, Any], user_api_key_dict: Any, response: Any
    ) -> Any:
        vault = self._vault_for(data)
        if vault is None:
            return response
        if _is_anthropic_shape(response):
            return _anthropic.restore_message(response, vault)
        return _openai.restore_completion(response, vault)

    async def async_post_call_failure_hook(self, *args: Any, **kwargs: Any) -> Any:
        data = kwargs.get("request_data") or next((a for a in args if isinstance(a, dict)), None)
        if isinstance(data, dict):
            self._vault_for(data)
        return None

    async def async_post_call_streaming_iterator_hook(
        self, user_api_key_dict: Any, response: Any, request_data: dict[str, Any]
    ) -> AsyncGenerator[Any, None]:
        vault = self._vault_for(request_data, keep=True)
        if vault is None:
            async for chunk in response:
                yield chunk
            return
        try:
            async for chunk in _openai.restore_astream(response, vault):
                yield chunk
        finally:
            self._vault_for(request_data)


def _looks_numeric(value: Any) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(x, int | float) for x in value)


def _is_anthropic_shape(response: Any) -> bool:
    content = response.get("content") if isinstance(response, dict) else getattr(response, "content", None)
    return (
        isinstance(content, list)
        and not hasattr(response, "choices")
        and "choices" not in (response if isinstance(response, dict) else {})
    )
