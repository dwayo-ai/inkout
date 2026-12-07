"""The redaction pipeline: extract, normalise, detect, resolve, transform, vault, rebuild."""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import time
from bisect import bisect_left
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

from inkout.context import has_context
from inkout.detectors import REGIONS, Detector, builtin_detectors, load_plugins
from inkout.detectors.negatives import follows_negative_label, negative_spans, overlaps_negative
from inkout.formats import walk_json, walk_messages
from inkout.ner import NERBackend, resolve_backend
from inkout.normalise import normalise
from inkout.profiles import Profile, category_of, get_profile
from inkout.restore import StreamRestorer, placeholder_pattern, restore, restore_stream
from inkout.types import Finding, InputTooLarge, Report, Scoring
from inkout.vault import DEFAULT_TEMPLATE, Vault, canonical, parse_template

OPERATORS = ("replace", "mask", "hash", "drop")
NER_ENTITIES = ("PERSON", "ADDRESS")
DEFAULT_MAX_CHARS = 2_000_000
log = logging.getLogger("inkout")
_HAS_DIGIT = re.compile(r"\d")


@dataclass(slots=True)
class Redaction:
    text: str
    findings: list[Finding]
    report: Report
    vault: Vault


@dataclass(slots=True)
class StructuredRedaction:
    """Result of redacting a message list or a JSON value."""

    value: Any
    findings: list[Finding]
    report: Report
    vault: Vault


@dataclass(slots=True)
class _Hit:
    start: int
    end: int
    entity: str
    score: float
    detector: str
    validated: bool
    priority: int


@dataclass(slots=True)
class _Pass:
    text: str
    findings: list[Finding] = field(default_factory=list)
    report: Report = field(default_factory=Report)


def _grouped(raw: str) -> bool:
    return any(c in raw for c in " -./+()")


class Scrubber:
    """Finds personal data, swaps it for placeholders and restores it later.

    ``regions`` picks which national detectors run (``US``, ``EU``, ``IN``, ``UK``); global
    detectors (email, card, IBAN, phone, IP) always run. ``profile`` (``dpdp``, ``gdpr`` or
    ``hipaa``) narrows the entity set and tags findings with a category. Detection is never
    100%: see the README's Limitations section.

    A ``Scrubber`` is read-only after construction, so one instance can be shared by every
    thread and asyncio task. Vaults are per conversation (they are also lock-protected).

    ``max_chars`` makes inkout raise :class:`InputTooLarge` for a longer string instead of
    scanning it (set it to ``None`` to disable). ``on_report`` is called with the
    :class:`Report` (counts only, never values) after every ``redact`` call, and the
    ``inkout`` logger writes the same counts at DEBUG level.
    """

    def __init__(
        self,
        regions: Iterable[str] = ("US", "EU", "IN"),
        profile: str | None = None,
        *,
        threshold: float = 0.5,
        entities: Iterable[str] | None = None,
        exclude: Iterable[str] = (),
        operators: dict[str, str] | None = None,
        allow: Iterable[str] = (),
        deny: Iterable[str] = (),
        placeholder: str = DEFAULT_TEMPLATE,
        include_p1: bool = True,
        ner: Any = None,
        salt: bytes | None = None,
        plugins: bool = True,
        scoring: Scoring | None = None,
        max_chars: int | None = DEFAULT_MAX_CHARS,
        on_report: Callable[[Report], None] | None = None,
        reveal: Iterable[str] = (),
    ) -> None:
        self.regions = tuple(r.upper() for r in regions)
        unknown = set(self.regions) - set(REGIONS)
        if unknown:
            raise ValueError(f"unknown regions {sorted(unknown)}; choose from {list(REGIONS)}")
        parse_template(placeholder)
        self.placeholder = placeholder
        self.profile: Profile | None = get_profile(profile)
        self.threshold = threshold
        self.operators = dict(operators or {})
        for entity, op in self.operators.items():
            if op not in OPERATORS:
                raise ValueError(f"operator for {entity} must be one of {OPERATORS}, got {op!r}")
        self.allow = {a.casefold().strip() for a in allow}
        self.deny = [d for d in deny if d]
        self._salt = salt if salt is not None else os.urandom(16)
        self._ner: NERBackend | None = resolve_backend(ner)
        self.scoring = scoring if scoring is not None else Scoring()
        self.max_chars = max_chars
        self.on_report = on_report
        self.reveal = frozenset(reveal)

        include = set(entities) if entities is not None else None
        skip = set(exclude)
        order = {r: i for i, r in enumerate(self.regions)}
        candidates = builtin_detectors() + (load_plugins() if plugins else [])
        chosen: list[Detector] = []
        for det in candidates:
            if det.region != "GLOBAL" and det.region not in order:
                continue
            if not include_p1 and det.tier == "P1":
                continue
            if self._entity_allowed(det.entity, include, skip):
                chosen.append(det)
        # earlier regions win ties between detectors that cover the same span
        chosen.sort(key=lambda d: (order.get(d.region, -1), -d.priority))
        self._detectors = chosen
        self._ner_entities = {e for e in NER_ENTITIES if self._entity_allowed(e, include, skip)}
        every_entity = {d.entity for d in candidates} | set(NER_ENTITIES) | {"CUSTOM"}
        self._lookalike = placeholder_pattern(placeholder, every_entity)

    def _entity_allowed(self, entity: str, include: set[str] | None, skip: set[str]) -> bool:
        if entity in skip or (include is not None and entity not in include):
            return False
        return self.profile is None or entity in self.profile.entities

    @property
    def entities(self) -> list[str]:
        """Entities this scrubber looks for."""
        names = {d.entity for d in self._detectors}
        if self._ner is not None:
            names |= self._ner_entities
        return sorted(names)

    # ------------------------------------------------------------------ detection

    def find(self, text: str, *, min_score: float | None = None, resolve: bool = True) -> list[Finding]:
        """Findings in ``text``. ``min_score=0`` with ``resolve=False`` shows every candidate,
        including the format-only matches that are normally not redacted (debug mode)."""
        floor = self.threshold if min_score is None else min_score
        return self._scan(text, None, floor, resolve)

    scan = find

    def _scan(self, text: str, path: str | None, floor: float, resolve: bool = True) -> list[Finding]:
        if not isinstance(text, str):
            raise TypeError(f"expected str, got {type(text).__name__}; decode bytes before redacting")
        if not text:
            return []
        if self.max_chars is not None and len(text) > self.max_chars:
            raise InputTooLarge(
                f"string of {len(text):,} characters exceeds max_chars={self.max_chars:,}; "
                "split it or raise the limit"
            )
        scoring = self.scoring
        norm = normalise(text)
        t = norm.text
        has_digit = re.search(r"\d", t) is not None
        spans: list[tuple[int, int]] | None = None
        hits: list[_Hit] = []
        for det in self._detectors:
            if det.needs == "digit":
                if not has_digit:
                    continue
            elif det.needs and not any(c in t for c in det.needs):
                continue
            words, extra = det.context_words, det.extra_context
            for start, end, verdict in det.find(t):
                ctx: bool | None = None
                if not det.neg_exempt:
                    # a label right before the value ("order no.") beats keywords farther away
                    if follows_negative_label(t, start):
                        continue
                    if spans is None:
                        spans = negative_spans(t)
                    if spans and overlaps_negative(start, end, spans):
                        ctx = has_context(t, start, end, words, extra, scoring.window)
                        if not ctx:
                            continue
                if verdict and det.weak == "none":
                    score = scoring.validated  # context cannot change the score, skip the search
                else:
                    if ctx is None:
                        ctx = has_context(t, start, end, words, extra, scoring.window)
                    if verdict:
                        score = scoring.validated
                        if not ctx and (det.weak == "always" or not _grouped(t[start:end])):
                            score = det.weak_score
                    else:
                        score = scoring.context if ctx else scoring.format_only
                if score < floor:
                    continue
                os_, oe = norm.to_original(start, end)
                hits.append(_Hit(os_, oe, det.entity, score, det.name, bool(verdict), det.priority))
        if self._ner is not None and self._ner_entities:
            for s, e, label, score in self._ner.extract(text):
                if label in self._ner_entities and score >= floor and e > s:
                    hits.append(_Hit(s, e, label, min(score, 0.9), f"ner:{self._ner.name}", False, 10))
        for word in self.deny:
            for m in re.finditer(re.escape(word), text, re.IGNORECASE):
                hits.append(_Hit(m.start(), m.end(), "CUSTOM", 1.0, "deny_list", True, 100))
        if self.allow:
            hits = [
                h
                for h in hits
                if h.detector == "deny_list" or text[h.start : h.end].casefold().strip() not in self.allow
            ]
        if resolve:
            hits = self._resolve(hits)
        else:
            hits.sort(key=lambda h: (h.start, h.end))
        return [
            Finding(
                h.entity,
                h.start,
                h.end,
                text[h.start : h.end],
                h.score,
                h.detector,
                h.validated,
                path,
            )
            for h in hits
        ]

    @staticmethod
    def _resolve(hits: list[_Hit]) -> list[_Hit]:
        """Keep the best of any overlapping findings: the longer span explains more of the text,
        then validated beats format-only, then entity priority."""
        # model-found names only fill the gaps between structured IDs, whatever their length
        ranked = sorted(
            hits,
            key=lambda h: (
                h.detector.startswith("ner:"),
                -(h.end - h.start),
                not h.validated,
                -h.priority,
                h.start,
            ),
        )
        starts: list[int] = []
        kept: list[_Hit] = []
        for h in ranked:
            i = bisect_left(starts, h.start)
            if i > 0 and kept[i - 1].end > h.start:
                continue
            if i < len(kept) and kept[i].start < h.end:
                continue
            starts.insert(i, h.start)
            kept.insert(i, h)
        return kept

    # ------------------------------------------------------------------ redaction

    def new_vault(self) -> Vault:
        """A fresh vault using this scrubber's placeholder template and ``reveal`` setting."""
        return Vault(self.placeholder, reveal=self.reveal)

    def redact(self, text: str, vault: Vault | None = None) -> Redaction:
        """Replace personal data in a string. Use ``result.vault`` to restore the reply."""
        if not isinstance(text, str):
            raise TypeError(f"expected str, got {type(text).__name__}; decode bytes before redacting")
        vault = vault if vault is not None else self.new_vault()
        self._reserve(text, vault)
        done = self._redact_text(text, vault, None)
        self._emit(done.report)
        return Redaction(done.text, done.findings, done.report, vault)

    def mask(self, text: str) -> str:
        """One-way masking for logs and traces: keeps the last four characters of each value,
        nothing is stored and nothing can be restored."""
        if not isinstance(text, str):
            raise TypeError(f"expected str, got {type(text).__name__}; decode bytes before redacting")
        return self._redact_text(text, self.new_vault(), None, force="mask").text

    def redact_messages(self, messages: Any, vault: Vault | None = None) -> tuple[Any, Vault]:
        """Redact an OpenAI or Anthropic message list, including tool calls and JSON
        arguments. Returns a new list (the input is not changed) and the vault."""
        done = self.redact_messages_full(messages, vault)
        return done.value, done.vault

    def redact_messages_full(self, messages: Any, vault: Vault | None = None) -> StructuredRedaction:
        """Like ``redact_messages`` but also returns the findings and the report. Works on a
        message list, one message, a content block, a system prompt or any nested mix."""
        return self._redact_structured(messages, vault, walk_messages)

    def redact_json(self, obj: Any, vault: Vault | None = None) -> StructuredRedaction:
        """Redact every string in a JSON-like value (dicts, lists, strings, integers)."""
        return self._redact_structured(obj, vault, walk_json)

    def _redact_structured(self, obj: Any, vault: Vault | None, walker: Any) -> StructuredRedaction:
        vault = vault if vault is not None else self.new_vault()
        findings: list[Finding] = []
        report = Report(profile=self.profile.name if self.profile else None)

        def reserve(text: str, path: str) -> str:
            self._reserve(text, vault)
            return text

        walker(obj, reserve)  # first pass: reserve look-alikes anywhere in the payload

        def fn(text: str, path: str) -> str:
            done = self._redact_text(text, vault, path)
            findings.extend(done.findings)
            report.merge(done.report)
            return done.text

        value = walker(obj, fn)
        self._emit(report)
        return StructuredRedaction(value, findings, report, vault)

    def _reserve(self, text: str, vault: Vault) -> None:
        """Keep text that already looks like a placeholder (typed by a user) from colliding
        with the ones the vault is about to issue."""
        pattern = self._lookalike
        if pattern is None or _HAS_DIGIT.search(text) is None:
            return
        for m in pattern.finditer(text):
            vault.reserve(vault.template.format(ENTITY=m.group(1).upper(), n=int(m.group(2))))

    def _emit(self, report: Report) -> None:
        if report.total and log.isEnabledFor(logging.DEBUG):
            log.debug("redacted %d value(s): %s", report.total, report.counts)
        if self.on_report is not None:
            self.on_report(report)

    def _redact_text(self, text: str, vault: Vault, path: str | None, force: str | None = None) -> _Pass:
        started = time.perf_counter()
        findings = self._scan(text, path, self.threshold)
        report = Report(profile=self.profile.name if self.profile else None, strings_scanned=1)
        pieces: list[str] = []
        pos = 0
        for f in findings:
            pieces.append(text[pos : f.start])
            pieces.append(self._transform(f, vault, force))
            pos = f.end
            report.counts[f.entity] = report.counts.get(f.entity, 0) + 1
            tag = self.profile.tag(f.entity) if self.profile else category_of(f.entity)
            report.categories[tag] = report.categories.get(tag, 0) + 1
            report.detector_versions[f.entity] = f.detector.rpartition("/v")[2] or "1"
        pieces.append(text[pos:])
        report.timing_ms = (time.perf_counter() - started) * 1000
        return _Pass("".join(pieces) if findings else text, findings, report)

    def _transform(self, f: Finding, vault: Vault, force: str | None) -> str:
        op = force or self.operators.get(f.entity) or self.operators.get("*") or "replace"
        if op == "replace":
            return vault.put(f.entity, f.text)
        if op == "mask":
            return _mask(f.text)
        if op == "hash":
            digest = hmac.new(self._salt, canonical(f.entity, f.text).encode(), hashlib.sha256)
            return f"<{f.entity}#{digest.hexdigest()[:10]}>"
        return ""

    # ------------------------------------------------------------------ restoring

    @staticmethod
    def restore(text: str, vault: Vault) -> str:
        """Put real values back in a model reply."""
        return restore(text, vault)

    @staticmethod
    def restore_stream(stream: Iterable[str], vault: Vault) -> Iterator[str]:
        """Restore a stream of text chunks, holding back partial placeholders."""
        return restore_stream(stream, vault)

    @staticmethod
    def stream_restorer(vault: Vault, *, json_escape: bool = False) -> StreamRestorer:
        return StreamRestorer(vault, json_escape=json_escape)

    def __repr__(self) -> str:
        profile = f", profile={self.profile.name!r}" if self.profile else ""
        return f"Scrubber(regions={list(self.regions)}{profile}, entities={len(self.entities)})"


def _mask(value: str, keep: int = 4) -> str:
    out: list[str] = []
    kept = 0
    for ch in reversed(value):
        if ch.isalnum():
            if kept < keep:
                out.append(ch)
                kept += 1
            else:
                out.append("*")
        else:
            out.append(ch)
    return "".join(reversed(out))


def entities_for(regions: Sequence[str] = ("US", "EU", "IN")) -> list[str]:
    return Scrubber(regions=regions, plugins=False).entities
