"""Detector interface and the regex-backed implementation most detectors use."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from typing import ClassVar

from inkout.context import KEYWORDS, compile_keywords

# Boundaries for IDs: not glued to letters or digits on either side.
L = r"(?<![A-Za-z0-9])"
R = r"(?![A-Za-z0-9])"
SEP = r"[ \-./]"

Verdict = bool | None  # True: validated; False: format only; None: reject
Match = tuple[int, int, Verdict]


class Detector:
    """Finds candidates for one entity.

    ``find`` yields ``(start, end, verdict)``. The pipeline then scores each candidate
    from the verdict, nearby context keywords and how the value is written.
    """

    entity: str = ""
    region: str = "GLOBAL"  # GLOBAL, US, IN, EU or UK: what the ``regions`` argument selects
    label: str = "Global"  # shown in the coverage table
    tier: str = "P0"
    version: str = "1"
    fmt: str = ""
    validation: str = ""
    priority: int = 50  # tie-breaker when two findings cover the same span
    keywords: tuple[str, ...] = ()
    keyword_group: str = ""
    # none: a validated match scores 0.95.
    # ungrouped: validated, but a bare run of digits needs context (0.45 without it).
    # always: validated, but only counts with context.
    weak: str = "none"
    weak_score: float = 0.45
    neg_exempt: bool = False  # skip the hard-negative rules (dates of birth are dates)
    needs: str = "digit"  # cheap pre-filter: "digit", "" for always, or characters of which one must appear
    extra_context: re.Pattern[str] | None = None
    patterns: ClassVar[tuple[re.Pattern[str], ...]] = ()  # for the ReDoS test

    def find(self, text: str) -> Iterator[Match]:  # pragma: no cover - interface
        raise NotImplementedError

    def all_patterns(self) -> tuple[re.Pattern[str], ...]:
        return self.patterns

    @property
    def context_words(self) -> re.Pattern[str] | None:
        words = self.keywords or KEYWORDS.get(self.keyword_group, ())
        return compile_keywords(tuple(words))

    @property
    def name(self) -> str:
        return f"{self.entity}/v{self.version}"


class RegexDetector(Detector):
    def __init__(
        self,
        entity: str,
        pattern: str,
        validate: Callable[[str], Verdict],
        *,
        region: str = "GLOBAL",
        label: str = "Global",
        tier: str = "P0",
        fmt: str = "",
        validation: str = "",
        priority: int = 50,
        keyword_group: str = "",
        weak: str = "none",
        weak_score: float = 0.45,
        neg_exempt: bool = False,
        needs: str = "digit",
        flags: int = 0,
        extra_context: str | None = None,
    ) -> None:
        self.entity = entity
        self.region = region
        self.label = label
        self.tier = tier
        self.fmt = fmt
        self.validation = validation
        self.priority = priority
        self.keyword_group = keyword_group
        self.weak = weak
        self.weak_score = weak_score
        self.neg_exempt = neg_exempt
        self.needs = needs
        self._pattern = re.compile(pattern, flags)
        self._validate = validate
        if extra_context:
            self.extra_context = re.compile(extra_context, re.IGNORECASE)

    def find(self, text: str) -> Iterator[Match]:
        validate = self._validate
        for m in self._pattern.finditer(text):
            verdict = validate(m.group(0))
            if verdict is not None:
                yield m.start(), m.end(), verdict

    def all_patterns(self) -> tuple[re.Pattern[str], ...]:
        return (self._pattern,)
