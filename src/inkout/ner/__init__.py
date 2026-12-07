"""Optional name and address detection.

The core never imports a model. Pass ``ner=True`` (or ``"gliner"``) to ``Scrubber`` to use
the GLiNER backend from the ``inkout[ner]`` extra, or pass any object with an ``extract``
method that returns ``(start, end, label, score)`` tuples where label is ``PERSON`` or
``ADDRESS``.
"""

from __future__ import annotations

from typing import Any, Protocol


class NERBackend(Protocol):
    name: str

    def extract(self, text: str) -> list[tuple[int, int, str, float]]: ...


def resolve_backend(ner: Any) -> NERBackend | None:
    if ner is None or ner is False:
        return None
    if ner is True or ner == "gliner":
        from inkout.ner.gliner_backend import GlinerBackend

        return GlinerBackend()
    if hasattr(ner, "extract"):
        return ner  # type: ignore[no-any-return]
    raise ValueError("ner must be True, 'gliner', or an object with an extract(text) method")
