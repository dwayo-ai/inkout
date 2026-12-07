"""Run the benchmark: precision, recall and F1 per entity, hard-negative false positives,
latency and import time."""

from __future__ import annotations

import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field

from inkout.bench.generator import Doc, generate, long_document
from inkout.scrubber import Scrubber

TARGETS = {
    "precision_p0": 0.98,
    "recall_p0": 0.95,
    "hard_negative_fp": 0.01,
    "import_ms": 100.0,
    "redact_2kb_ms": 5.0,
}


@dataclass(slots=True)
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 1.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 1.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


@dataclass(slots=True)
class Result:
    docs: int
    seed: int
    per_entity: dict[str, Counts] = field(default_factory=dict)
    negatives_total: int = 0
    negatives_hit: int = 0
    negatives_by_kind: dict[str, list[int]] = field(default_factory=dict)
    redact_2kb_ms: float = 0.0
    import_ms: float = 0.0
    p0_entities: set[str] = field(default_factory=set)
    misses: list[str] = field(default_factory=list)

    def micro(self, entities: set[str]) -> Counts:
        total = Counts()
        for entity in entities:
            c = self.per_entity.get(entity)
            if c:
                total.tp += c.tp
                total.fp += c.fp
                total.fn += c.fn
        return total

    @property
    def hard_negative_fp(self) -> float:
        return self.negatives_hit / self.negatives_total if self.negatives_total else 0.0


def _overlap(a: tuple[int, int], b: tuple[int, int]) -> float:
    inter = min(a[1], b[1]) - max(a[0], b[0])
    if inter <= 0:
        return 0.0
    return inter / (max(a[1], b[1]) - min(a[0], b[0]))


def evaluate(docs: list[Doc], scrubbers: dict[str, Scrubber], keep_misses: int = 25) -> Result:
    """Each document is scanned by the scrubber for its own region, as in a real deployment.
    Documents with no personal data run against every region at once, the strictest setting."""
    result = Result(len(docs), 0)
    result.p0_entities = {d.entity for s in scrubbers.values() for d in s._detectors if d.tier == "P0"}
    for doc in docs:
        found = scrubbers[doc.region].find(doc.text)
        matched: set[int] = set()
        for start, end, entity in doc.spans:
            counts = result.per_entity.setdefault(entity, Counts())
            hit = next(
                (
                    i
                    for i, f in enumerate(found)
                    if i not in matched
                    and f.entity == entity
                    and _overlap((start, end), (f.start, f.end)) >= 0.5
                ),
                None,
            )
            if hit is None:
                counts.fn += 1
                if len(result.misses) < keep_misses:
                    result.misses.append(f"MISS {entity} {doc.text[start:end]!r} in {doc.kind}")
            else:
                counts.tp += 1
                matched.add(hit)
        for neg_start, neg_end, kind in doc.negatives:
            result.negatives_total += 1
            bucket = result.negatives_by_kind.setdefault(kind, [0, 0])
            bucket[1] += 1
            if any(_overlap((neg_start, neg_end), (f.start, f.end)) > 0 for f in found):
                result.negatives_hit += 1
                bucket[0] += 1
        for i, f in enumerate(found):
            if i not in matched:
                result.per_entity.setdefault(f.entity, Counts()).fp += 1
                if len(result.misses) < keep_misses:
                    result.misses.append(f"FALSE POSITIVE {f.entity} {f.text!r} in {doc.kind}")
    return result


def measure_latency(scrubber: Scrubber, runs: int = 200, seed: int = 11) -> float:
    import random

    rng = random.Random(seed)
    texts = [long_document(rng, 2000) for _ in range(20)]
    for t in texts:  # warm up regex caches
        scrubber.redact(t)
    samples = []
    for i in range(runs):
        t = texts[i % len(texts)]
        start = time.perf_counter()
        scrubber.redact(t)
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


def measure_import(repeats: int = 7) -> float:
    code = "import time; t = time.perf_counter(); import inkout; print((time.perf_counter() - t) * 1000)"
    samples = []
    for _ in range(repeats):
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
        samples.append(float(out.stdout.strip()))
    return statistics.median(samples)


def run(
    docs: int = 2000,
    seed: int = 7,
    regions: tuple[str, ...] = ("US", "EU", "IN", "UK"),
    latency: bool = True,
) -> Result:
    scrubbers = {region: Scrubber(regions=(region,)) for region in regions}
    scrubbers["NONE"] = Scrubber(regions=regions)
    result = evaluate(generate(docs, seed, regions), scrubbers)
    result.seed = seed
    if latency:
        result.redact_2kb_ms = measure_latency(Scrubber(regions=("US", "EU", "IN")))
        result.import_ms = measure_import()
    return result


def to_markdown(result: Result) -> str:
    p0 = result.micro(result.p0_entities)
    rows = [
        "| Entity | Tier | Precision | Recall | F1 | TP | FP | FN |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entity in sorted(result.per_entity):
        c = result.per_entity[entity]
        tier = "P0" if entity in result.p0_entities else "P1"
        rows.append(
            f"| {entity} | {tier} | {c.precision:.3f} | {c.recall:.3f} | {c.f1:.3f} | {c.tp} | {c.fp} | {c.fn} |"
        )
    lines = [
        f"Synthetic benchmark: {result.docs} documents, seed {result.seed}.",
        "",
        *rows,
        "",
        "| Metric | Result | Target |",
        "| --- | --- | --- |",
        f"| Precision, P0 entities (micro) | {p0.precision:.3f} | ≥ {TARGETS['precision_p0']} |",
        f"| Recall, P0 entities (micro) | {p0.recall:.3f} | ≥ {TARGETS['recall_p0']} |",
        f"| False positives on hard negatives | {result.hard_negative_fp:.2%} ({result.negatives_hit} of {result.negatives_total}) | ≤ {TARGETS['hard_negative_fp']:.0%} |",
    ]
    if result.redact_2kb_ms:
        lines += [
            f"| Redact 2 KB of text, core only (median) | {result.redact_2kb_ms:.2f} ms | < {TARGETS['redact_2kb_ms']:.0f} ms |",
            f"| Core import time (median) | {result.import_ms:.0f} ms | < {TARGETS['import_ms']:.0f} ms |",
        ]
    return "\n".join(lines)


def to_dict(result: Result) -> dict[str, object]:
    p0 = result.micro(result.p0_entities)
    return {
        "docs": result.docs,
        "seed": result.seed,
        "p0_precision": round(p0.precision, 4),
        "p0_recall": round(p0.recall, 4),
        "hard_negative_fp": round(result.hard_negative_fp, 4),
        "redact_2kb_ms": round(result.redact_2kb_ms, 3),
        "import_ms": round(result.import_ms, 1),
        "entities": {
            e: {
                "precision": round(c.precision, 4),
                "recall": round(c.recall, 4),
                "f1": round(c.f1, 4),
                "tp": c.tp,
                "fp": c.fp,
                "fn": c.fn,
            }
            for e, c in sorted(result.per_entity.items())
        },
    }
