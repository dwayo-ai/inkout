"""Helpers shared by the client wrappers: attribute or key access on SDK objects or dicts."""

from __future__ import annotations

import copy
from typing import Any


def get(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def put(obj: Any, name: str, value: Any) -> None:
    if isinstance(obj, dict):
        obj[name] = value
    else:
        setattr(obj, name, value)


def clone(obj: Any) -> Any:
    copier = getattr(obj, "model_copy", None)
    return copier(deep=True) if copier is not None else copy.deepcopy(obj)
