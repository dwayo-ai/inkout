"""Public result types. None of them except ``Finding`` ever holds a raw value."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class InputTooLarge(ValueError):
    """A string was longer than ``Scrubber(max_chars=...)``. inkout refuses rather than skip it,
    so oversized input can never slip through unredacted."""


@dataclass(frozen=True, slots=True)
class Scoring:
    """How a candidate is scored. Tune these only with a benchmark in hand.

    ``validated``: passed a checksum or strict rule. ``context``: right format plus a keyword
    within ``window`` characters on the same line. ``format_only``: right format, nothing
    else. A candidate is redacted when its score reaches the scrubber's ``threshold``.
    """

    validated: float = 0.95
    context: float = 0.80
    format_only: float = 0.40
    window: int = 40


@dataclass(frozen=True, slots=True)
class Finding:
    """One piece of personal data found in the input.

    ``text`` is the raw value, so treat a ``Finding`` like the data it came from. It is left
    out of ``repr`` so a logged or printed result does not carry the value.
    ``start`` and ``end`` are offsets into the original string, ``path`` locates the
    string inside a message list or JSON object (for example ``messages[2].content``).
    """

    entity: str
    start: int
    end: int
    text: str = field(repr=False)
    score: float
    detector: str
    validated: bool
    path: str | None = None

    def redacted_repr(self) -> str:
        """Entity, offsets and score only, safe to log."""
        where = f"{self.path}:" if self.path else ""
        return f"{self.entity}@{where}{self.start}-{self.end} score={self.score:.2f}"


@dataclass(slots=True)
class Report:
    """Counts only. Never holds raw values."""

    counts: dict[str, int] = field(default_factory=dict)
    categories: dict[str, int] = field(default_factory=dict)
    profile: str | None = None
    detector_versions: dict[str, str] = field(default_factory=dict)
    timing_ms: float = 0.0
    strings_scanned: int = 0

    @property
    def total(self) -> int:
        return sum(self.counts.values())

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "counts": dict(self.counts),
            "categories": dict(self.categories),
            "profile": self.profile,
            "detector_versions": dict(self.detector_versions),
            "timing_ms": round(self.timing_ms, 3),
            "strings_scanned": self.strings_scanned,
        }

    def merge(self, other: Report) -> None:
        for k, n in other.counts.items():
            self.counts[k] = self.counts.get(k, 0) + n
        for k, n in other.categories.items():
            self.categories[k] = self.categories.get(k, 0) + n
        self.detector_versions.update(other.detector_versions)
        self.timing_ms += other.timing_ms
        self.strings_scanned += other.strings_scanned
