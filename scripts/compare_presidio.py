"""Run inkout and Microsoft Presidio on the same synthetic documents and print a Markdown report.

    pip install -e . presidio-analyzer gliner "transformers<5" sentencepiece protobuf
    python -m spacy download en_core_web_lg
    python scripts/compare_presidio.py --docs 2000 --seed 101 > docs/comparison-results.md

What it measures, and what it does not
--------------------------------------
* Both tools see exactly the same text. Gold labels come from the generator that builds every
  value with a valid checksum, so a value counts only if the tool finds that value.
* Entity names differ between tools, so findings are grouped into families (all phone
  numbers are PHONE, and so on). Only families that **both** tools can produce are scored.
* Presidio is run three ways: as shipped (default recognizers), with its country recognizers
  added for every family inkout also covers (the most favourable setup for Presidio), and at
  two score thresholds, because its library default (0.0) returns everything.
* The data is synthetic and was written by the inkout authors. It is a like-for-like check,
  not a verdict. Presidio is configured for English only, as shipped.
"""

from __future__ import annotations

import argparse
import statistics
import subprocess
import sys
import time
import warnings
from dataclasses import dataclass, field

warnings.filterwarnings("ignore")

from presidio_analyzer import AnalyzerEngine  # noqa: E402
from presidio_analyzer import predefined_recognizers as pr  # noqa: E402

from inkout import Scrubber  # noqa: E402
from inkout.bench import generator  # noqa: E402
from inkout.bench.generator import Doc, long_document  # noqa: E402

# family -> (inkout entities, Presidio entity names)
FAMILIES: dict[str, tuple[set[str], set[str]]] = {
    "EMAIL": ({"EMAIL_ADDRESS"}, {"EMAIL_ADDRESS"}),
    "CARD": ({"CREDIT_CARD"}, {"CREDIT_CARD"}),
    "IBAN": ({"IBAN_CODE"}, {"IBAN_CODE"}),
    "PHONE": ({"PHONE_NUMBER", "US_PHONE", "IN_PHONE"}, {"PHONE_NUMBER"}),
    "IP": ({"IP_ADDRESS"}, {"IP_ADDRESS"}),
    "US_SSN": ({"US_SSN"}, {"US_SSN"}),
    "US_ITIN": ({"US_ITIN"}, {"US_ITIN"}),
    "US_ROUTING": ({"US_ROUTING"}, {"ABA_ROUTING_NUMBER"}),
    "US_MBI": ({"US_MBI"}, {"US_MBI"}),
    "IN_AADHAAR": ({"IN_AADHAAR"}, {"IN_AADHAAR"}),
    "IN_PAN": ({"IN_PAN"}, {"IN_PAN"}),
    "IN_GSTIN": ({"IN_GSTIN"}, {"IN_GSTIN"}),
    "IN_VOTER": ({"IN_VOTER_ID"}, {"IN_VOTER"}),
    "IN_PASSPORT": ({"IN_PASSPORT"}, {"IN_PASSPORT"}),
    "DE_TAX_ID": ({"DE_TAX_ID"}, {"DE_TAX_ID"}),
    "ES_ID": ({"ES_DNI", "ES_NIE"}, {"ES_NIF", "ES_NIE"}),
    "IT_FISCAL": ({"IT_FISCAL_CODE"}, {"IT_FISCAL_CODE"}),
    "UK_NINO": ({"UK_NINO"}, {"UK_NINO"}),
    "UK_NHS": ({"UK_NHS"}, {"UK_NHS"}),
}
COUNTRY_RECOGNIZERS = [
    "AbaRoutingRecognizer", "UsMbiRecognizer", "InAadhaarRecognizer", "InPanRecognizer",
    "InGstinRecognizer", "InVoterRecognizer", "InPassportRecognizer", "DeTaxIdRecognizer",
    "EsNifRecognizer", "EsNieRecognizer", "ItFiscalCodeRecognizer", "UkNinoRecognizer",
]  # fmt: skip


def inkout_family(entity: str) -> str | None:
    return next((f for f, (ours, _) in FAMILIES.items() if entity in ours), None)


def presidio_family(entity: str) -> str | None:
    return next((f for f, (_, theirs) in FAMILIES.items() if entity in theirs), None)


def build_presidio(country_recognizers: bool) -> AnalyzerEngine:
    engine = AnalyzerEngine()
    if country_recognizers:
        for name in COUNTRY_RECOGNIZERS:
            engine.registry.add_recognizer(getattr(pr, name)(supported_language="en"))
    return engine


@dataclass
class Tally:
    tp: int = 0
    fp: int = 0
    fn: int = 0


@dataclass
class Score:
    per_family: dict[str, Tally] = field(default_factory=dict)
    neg_total: int = 0
    neg_hit_any: int = 0
    neg_hit_family: int = 0
    ms: list[float] = field(default_factory=list)


def overlap(a: tuple[int, int], b: tuple[int, int]) -> float:
    inter = min(a[1], b[1]) - max(a[0], b[0])
    return 0.0 if inter <= 0 else inter / (max(a[1], b[1]) - min(a[0], b[0]))


def score_doc(doc: Doc, found: list[tuple[int, int, str | None]], score: Score, supported: set[str]) -> None:
    """``found`` holds (start, end, family or None) for every finding the tool produced."""
    used: set[int] = set()
    for start, end, entity in doc.spans:
        family = inkout_family(entity)
        if family is None or family not in supported:
            continue
        tally = score.per_family.setdefault(family, Tally())
        hit = next(
            (
                i
                for i, f in enumerate(found)
                if i not in used and f[2] == family and overlap((start, end), (f[0], f[1])) >= 0.5
            ),
            None,
        )
        if hit is None:
            tally.fn += 1
        else:
            tally.tp += 1
            used.add(hit)
    for i, (_s, _e, family) in enumerate(found):
        if i not in used and family in supported:
            score.per_family.setdefault(family, Tally()).fp += 1
    for ns, ne, _kind in doc.negatives:
        score.neg_total += 1
        touching = [f for f in found if overlap((ns, ne), (f[0], f[1])) > 0]
        score.neg_hit_any += bool(touching)
        score.neg_hit_family += any(f[2] in supported for f in touching)


def run_inkout(docs: list[Doc], supported: set[str]) -> Score:
    scrubbers = {r: Scrubber(regions=(r,), plugins=False) for r in ("US", "EU", "IN", "UK")}
    scrubbers["NONE"] = Scrubber(regions=("US", "EU", "IN", "UK"), plugins=False)
    score = Score()
    for doc in docs:
        started = time.perf_counter()
        findings = scrubbers[doc.region].find(doc.text)
        score.ms.append((time.perf_counter() - started) * 1000)
        score_doc(doc, [(f.start, f.end, inkout_family(f.entity)) for f in findings], score, supported)
    return score


def run_presidio(docs: list[Doc], engine: AnalyzerEngine, threshold: float, supported: set[str]) -> Score:
    score = Score()
    for doc in docs:
        started = time.perf_counter()
        results = engine.analyze(text=doc.text, language="en", score_threshold=threshold)
        score.ms.append((time.perf_counter() - started) * 1000)
        found = [(r.start, r.end, presidio_family(r.entity_type)) for r in results]
        score_doc(doc, found, score, supported)
    return score


def micro(score: Score, families: set[str] | None = None) -> tuple[float, float, int, int, int]:
    tp = fp = fn = 0
    for family, t in score.per_family.items():
        if families is None or family in families:
            tp, fp, fn = tp + t.tp, fp + t.fp, fn + t.fn
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return precision, recall, tp, fp, fn


def median_ms_for_2kb(analyze, runs: int = 60) -> float:  # type: ignore[no-untyped-def]
    import random

    rng = random.Random(11)
    texts = [long_document(rng, 2000) for _ in range(10)]
    for t in texts[:3]:
        analyze(t)
    samples = []
    for i in range(runs):
        started = time.perf_counter()
        analyze(texts[i % len(texts)])
        samples.append((time.perf_counter() - started) * 1000)
    return statistics.median(samples)


def cold_start(code: str) -> float:
    samples = []
    for _ in range(3):
        started = time.perf_counter()
        subprocess.run([sys.executable, "-W", "ignore", "-c", code], check=True, capture_output=True)
        samples.append((time.perf_counter() - started) * 1000)
    return statistics.median(samples)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docs", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=101)
    args = parser.parse_args()

    docs = generator.generate(args.docs, args.seed)
    plain = build_presidio(False)
    plus = build_presidio(True)
    # a family is scored only when the compared Presidio setup can produce it
    plain_entities = {e for r in plain.registry.recognizers for e in r.supported_entities}
    plus_entities = {e for r in plus.registry.recognizers for e in r.supported_entities}

    def families_for(entities: set[str]) -> set[str]:
        return {f for f, (_, theirs) in FAMILIES.items() if theirs & entities}

    fam_plain, fam_plus = families_for(plain_entities), families_for(plus_entities)

    rows = [
        ("inkout 0.1 (core)", run_inkout(docs, fam_plus), fam_plus),
        (
            "Presidio, default recognizers, threshold 0.0 (library default)",
            run_presidio(docs, plain, 0.0, fam_plain),
            fam_plain,
        ),
        (
            "Presidio, default recognizers, threshold 0.5",
            run_presidio(docs, plain, 0.5, fam_plain),
            fam_plain,
        ),
        ("Presidio + country recognizers, threshold 0.0", run_presidio(docs, plus, 0.0, fam_plus), fam_plus),
        ("Presidio + country recognizers, threshold 0.5", run_presidio(docs, plus, 0.5, fam_plus), fam_plus),
    ]

    print(f"# inkout vs Presidio on {args.docs} synthetic documents (seed {args.seed})\n")
    import importlib.metadata as md

    print(
        f"Presidio analyzer {md.version('presidio-analyzer')}, spaCy {md.version('spacy')} with en_core_web_lg. "
        f"inkout {md.version('inkout')}. Run on {sys.platform}, Python {sys.version.split()[0]}.\n"
    )
    print("## Same families for everyone\n")
    print(
        "Only the families that every compared setup can produce are scored, so no tool is marked down for an entity it does not claim.\n"
    )
    common = fam_plain & fam_plus
    print("Families scored: " + ", ".join(sorted(common)) + ".\n")
    print(
        "| Setup | Precision | Recall | FP | FN | Hard-negative FP (any entity) | Hard-negative FP (scored families) |"
    )
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for name, score, _ in rows:
        p, r, _tp, fp, fn = micro(score, common)
        n = score.neg_total or 1
        print(
            f"| {name} | {p:.3f} | {r:.3f} | {fp} | {fn} | {score.neg_hit_any / n:.1%} ({score.neg_hit_any}/{score.neg_total}) | {score.neg_hit_family / n:.1%} |"
        )

    print("\n## Country families Presidio needs extra recognizers for\n")
    only_plus = fam_plus - fam_plain
    print(
        "Families: "
        + ", ".join(sorted(only_plus))
        + ". Not produced by Presidio's default setup, so scored against the 'country recognizers' rows only.\n"
    )
    print("| Setup | Precision | Recall | FP | FN |")
    print("| --- | --- | --- | --- | --- |")
    for name, score, _ in (rows[0], rows[3], rows[4]):
        p, r, _tp, fp, fn = micro(score, only_plus)
        print(f"| {name} | {p:.3f} | {r:.3f} | {fp} | {fn} |")

    print("\n## Per family (inkout vs best Presidio setup: country recognizers, threshold 0.5)\n")
    print("| Family | inkout P | inkout R | Presidio P | Presidio R |")
    print("| --- | --- | --- | --- | --- |")
    ours, theirs = rows[0][1], rows[4][1]
    for family in sorted(fam_plus):
        a, b = ours.per_family.get(family, Tally()), theirs.per_family.get(family, Tally())

        def pr_(t: Tally) -> tuple[str, str]:
            p = t.tp / (t.tp + t.fp) if t.tp + t.fp else 1.0
            r = t.tp / (t.tp + t.fn) if t.tp + t.fn else 1.0
            return f"{p:.2f}", f"{r:.2f}"

        print(f"| {family} | {pr_(a)[0]} | {pr_(a)[1]} | {pr_(b)[0]} | {pr_(b)[1]} |")

    covered = {f for f, (o, _) in FAMILIES.items() if o}
    inkout_only = sorted(
        {d.entity for d in Scrubber(regions=("US", "EU", "IN", "UK"), plugins=False)._detectors}
        - {e for f in covered for e in FAMILIES[f][0]}
    )
    print("\n## Entities inkout covers that this comparison does not score\n")
    print(", ".join(inkout_only) + ".\n")
    print(
        "Some of these have a Presidio recognizer that is not wired into the comparison here (for example EU VAT, IT/DE/FR numbers other than those listed); the comparison only scores what is mapped above.\n"
    )

    print("## Speed and footprint\n")
    s = Scrubber(regions=("US", "EU", "IN"), plugins=False)
    ink_ms = median_ms_for_2kb(s.redact)
    pre_ms = median_ms_for_2kb(lambda t: plain.analyze(text=t, language="en"))
    plus_ms = median_ms_for_2kb(lambda t: plus.analyze(text=t, language="en"))
    print("| | median ms per dense 2 KB document |")
    print("| --- | --- |")
    print(f"| inkout core | {ink_ms:.1f} |")
    print(f"| Presidio default | {pre_ms:.1f} |")
    print(f"| Presidio + country recognizers | {plus_ms:.1f} |")
    ink_cold = cold_start("import inkout; from inkout import Scrubber; Scrubber().redact('a@b.com')")
    pre_cold = cold_start(
        "from presidio_analyzer import AnalyzerEngine; AnalyzerEngine().analyze(text='a@b.com', language='en')"
    )
    print(
        f"\nCold start (new process: import, build, first call), median of 3: inkout {ink_cold:.0f} ms, Presidio {pre_cold:.0f} ms.\n"
    )


if __name__ == "__main__":
    main()
