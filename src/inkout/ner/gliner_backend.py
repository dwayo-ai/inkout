"""GLiNER backend for names and addresses. Needs ``pip install 'inkout[ner]'``."""

from __future__ import annotations

from typing import Any

DEFAULT_MODEL = "urchade/gliner_multi_pii-v1"
_LABELS = {"person": "PERSON", "address": "ADDRESS"}
_CHUNK = 1200
_OVERLAP = 100


class GlinerBackend:
    name = "gliner"

    def __init__(self, model: str = DEFAULT_MODEL, *, threshold: float = 0.5) -> None:
        try:
            from gliner import GLiNER
        except ImportError as exc:
            raise ImportError("names and addresses need the 'ner' extra: pip install 'inkout[ner]'") from exc
        self._model: Any = GLiNER.from_pretrained(model)
        self.threshold = threshold

    def extract(self, text: str) -> list[tuple[int, int, str, float]]:
        found: dict[tuple[int, int], tuple[int, int, str, float]] = {}
        step = _CHUNK - _OVERLAP
        for offset in range(0, max(len(text), 1), step):
            chunk = text[offset : offset + _CHUNK]
            if not chunk.strip():
                continue
            for ent in self._model.predict_entities(chunk, list(_LABELS), threshold=self.threshold):
                label = _LABELS.get(str(ent["label"]).lower())
                if label is None:
                    continue
                span = (offset + int(ent["start"]), offset + int(ent["end"]))
                prior = found.get(span)
                if prior is None or float(ent["score"]) > prior[3]:
                    found[span] = (span[0], span[1], label, float(ent["score"]))
        return sorted(found.values())
