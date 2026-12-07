"""Walking OpenAI and Anthropic message lists and JSON tool arguments.

Only the text a person or a tool could have written is passed to the redactor. Structural
fields (roles, ids, tool names, image data, cache controls) are left alone, and JSON
arguments are parsed so values are redacted without breaking the JSON.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

TextFn = Callable[[str, str], str]  # (text, path) -> new text

_STRUCTURAL = frozenset(
    {
        "role", "type", "id", "tool_call_id", "tool_use_id", "name", "model", "image_url", "url",
        "source", "data", "media_type", "index", "cache_control", "finish_reason", "stop_reason",
        "object", "created", "call_id", "status", "image", "file_id", "format",
    }
)  # fmt: skip


def walk_json(obj: Any, fn: TextFn, path: str = "$") -> Any:
    """Redact every string value (and integer, which can hold a card number) in a JSON value.
    Keys are not touched."""
    if isinstance(obj, str):
        return fn(obj, path)
    if isinstance(obj, bool):
        return obj
    if isinstance(obj, int):
        text = str(obj)
        new = fn(text, path)
        return obj if new == text else new
    if isinstance(obj, list):
        return [walk_json(x, fn, f"{path}[{i}]") for i, x in enumerate(obj)]
    if isinstance(obj, dict):
        return {k: walk_json(x, fn, f"{path}.{k}") for k, x in obj.items()}
    return obj


def _walk_json_string(text: str, fn: TextFn, path: str) -> str:
    try:
        parsed = json.loads(text)
    except ValueError:
        return fn(text, path)
    if not isinstance(parsed, dict | list):
        return fn(text, path)
    new = walk_json(parsed, fn, path)
    return text if new == parsed else json.dumps(new, ensure_ascii=False)


def walk_messages(obj: Any, fn: TextFn, path: str = "messages") -> Any:
    """Redact the text parts of a message list, a single message or a content block.

    Understands plain string content, OpenAI content parts and ``tool_calls``, legacy
    ``function_call``, Anthropic ``text``, ``tool_use`` (``input``) and ``tool_result``
    blocks, and the Responses API ``input_text`` and ``output_text`` parts.
    """
    if isinstance(obj, str):
        return fn(obj, path)
    if isinstance(obj, list):
        return [walk_messages(x, fn, f"{path}[{i}]") for i, x in enumerate(obj)]
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for key, value in obj.items():
            where = f"{path}.{key}"
            if key in _STRUCTURAL:
                out[key] = value
            elif key == "arguments" and isinstance(value, str):
                out[key] = _walk_json_string(value, fn, where)
            elif key in ("arguments", "input") and isinstance(value, dict | list):
                out[key] = walk_json(value, fn, where)
            else:
                out[key] = walk_messages(value, fn, where)
        return out
    return obj
