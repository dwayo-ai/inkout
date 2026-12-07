"""Unicode normalisation with an offset map back to the original text.

NFKC folds full-width and compatibility characters, Indic and other non-ASCII decimal
digits become ASCII digits, dash variants become ``-`` and zero-width characters are
dropped. Detectors work on the normalised text; findings are mapped back so the
original string is what gets redacted.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_DASHES = frozenset("‐‑‒–—―−﹘﹣－")
_ZERO_WIDTH = frozenset("​‌‍⁠﻿­")


@dataclass(frozen=True, slots=True)
class Normalised:
    text: str
    # offsets[i] is the index in the original string of the character that produced text[i].
    # ``None`` means the text was ASCII and is its own original.
    offsets: tuple[int, ...] | None

    def to_original(self, start: int, end: int) -> tuple[int, int]:
        if self.offsets is None:
            return start, end
        return self.offsets[start], self.offsets[end - 1] + 1


_NON_ASCII = re.compile(r"[^\x00-\x7f]+")


def normalise(original: str) -> Normalised:
    if original.isascii():
        return Normalised(original, None)
    out: list[str] = []
    offsets: list[int] = []
    pos = 0
    for run in _NON_ASCII.finditer(original):
        if run.start() > pos:  # ASCII stretch: copy as is
            out.append(original[pos : run.start()])
            offsets.extend(range(pos, run.start()))
        for i in range(run.start(), run.end()):
            for c in unicodedata.normalize("NFKC", original[i]):
                if c in _ZERO_WIDTH:
                    continue
                if c in _DASHES:
                    c = "-"
                elif not c.isascii():
                    digit = unicodedata.decimal(c, None)
                    if digit is not None:
                        c = str(digit)
                out.append(c)
                offsets.append(i)
        pos = run.end()
    if pos < len(original):
        out.append(original[pos:])
        offsets.extend(range(pos, len(original)))
    return Normalised("".join(out), tuple(offsets))
