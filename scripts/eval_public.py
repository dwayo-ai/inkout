"""Score inkout and Presidio on public, permissively licensed PII datasets nobody here wrote.

    pip install -e . presidio-analyzer pyarrow && python -m spacy download en_core_web_lg
    # download the test splits (Apache-2.0) into one folder:
    #   gretelai/synthetic_pii_finance_multilingual: data/<Language>_test-00000-of-00001.parquet
    #   gretelai/gretel-pii-masking-en-v1:           data/test-00000-of-00001.parquet
    python scripts/eval_public.py --data /path/to/folder --per-set 300 > docs/public-eval.md

The ai4privacy 300k dataset is not used: its license is non-commercial.

How it scores
-------------
* Gold labels come from the datasets (LLM-generated documents with labelled spans).
  Only labels both tools can produce are scored for recall; everything else is "unmapped".
* A finding is a TP if it overlaps a gold span whose label maps to its family, *neutral* if
  it overlaps some other gold span (for example an employee id read as a phone number), and
  an FP if it overlaps no gold span. Precision is shown without and with neutrals counted
  as errors. The gold labels can be incomplete, so FPs are listed for inspection.
* Presidio runs English only, as shipped, with and without its country recognizers, at
  several score thresholds taken from one pass, so nothing here is tuned on this data.
"""

from __future__ import annotations

import argparse
import ast
import glob
import json
import os
import random
import re
import sys
import warnings
from collections import defaultdict
from dataclasses import dataclass, field

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(__file__))

import pyarrow.parquet as pq  # noqa: E402
from compare_presidio import build_presidio, inkout_family, presidio_family  # noqa: E402

from inkout import Scrubber  # noqa: E402
from inkout import validators as v  # noqa: E402

IDS = {"US_SSN", "US_ITIN", "ES_ID", "IT_FISCAL", "UK_NINO", "DE_TAX_ID", "IN_AADHAAR", "UK_NHS"}
LABEL_FAMILIES: dict[str, set[str]] = {
    "email": {"EMAIL"},
    "phone_number": {"PHONE"},
    "credit_card_number": {"CARD"},
    "iban": {"IBAN"},
    "ipv4": {"IP"},
    "ipv6": {"IP"},
    "ssn": IDS,
    "bank_routing_number": {"US_ROUTING"},
    "passport_number": {"IN_PASSPORT"},
}
THRESHOLDS = (0.0, 0.3, 0.5, 0.7)

Span = tuple[int, int, str]  # start, end, label

# Gold values from LLM-written data often fail their own checksum. These checks split the gold
# so recall can be shown on the values that are real (checksum-valid) as well as on all of them.
VALIDITY = {
    "credit_card_number": lambda t: v.credit_card(v.digits_only(t)),
    "iban": lambda t: v.iban(re.sub(r"[ \-]", "", t).upper()),
    "bank_routing_number": lambda t: v.aba_routing(v.digits_only(t)),
}


@dataclass
class Doc:
    source: str
    text: str
    gold: list[Span]


def load(data: str, per_set: int, seed: int, split: str) -> list[Doc]:
    rng = random.Random(seed)
    docs: list[Doc] = []
    for path in sorted(glob.glob(os.path.join(data, f"fin_*_{split}-*.parquet"))):
        name = os.path.basename(path).split("_")[1]
        rows = pq.read_table(path, columns=["generated_text", "pii_spans"]).to_pylist()
        rng.shuffle(rows)
        for r in rows[:per_set]:
            spans = [(s["start"], s["end"], s["label"]) for s in json.loads(r["pii_spans"])]
            docs.append(Doc(f"finance/{name}", r["generated_text"], spans))
    path = os.path.join(data, f"gretel_en_{split}.parquet")
    rows = pq.read_table(path, columns=["text", "entities"]).to_pylist()
    rng.shuffle(rows)
    for r in rows[:per_set]:
        entities = ast.literal_eval(r["entities"]) if isinstance(r["entities"], str) else r["entities"]
        gold: list[Span] = []
        for e in entities:
            for m in re.finditer(re.escape(e["entity"]), r["text"]):
                gold += [(m.start(), m.end(), t) for t in e["types"]]
        docs.append(Doc("gretel-en", r["text"], gold))
    return docs


def overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


@dataclass
class Result:
    recall: dict[str, list[int]] = field(default_factory=lambda: defaultdict(lambda: [0, 0]))
    valid: dict[str, list[int]] = field(default_factory=lambda: defaultdict(lambda: [0, 0]))
    tp: int = 0
    neutral: int = 0
    fp: int = 0
    fp_examples: list[str] = field(default_factory=list)
    fp_by_family: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    misses: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))


def score(docs: list[Doc], found: list[list[tuple[int, int, str | None]]]) -> Result:
    res = Result()
    for doc, hits in zip(docs, found, strict=True):
        scored = [(s, e, f) for s, e, f in hits if f is not None]
        for s, e, label in doc.gold:
            if label in LABEL_FAMILIES:
                res.recall[label][1] += 1
                found_it = any(overlaps((s, e), (a, b)) and f in LABEL_FAMILIES[label] for a, b, f in scored)
                res.recall[label][0] += found_it
                check = VALIDITY.get(label)
                if check is not None and check(doc.text[s:e]):
                    res.valid[label][1] += 1
                    res.valid[label][0] += found_it
                if not found_it and len(res.misses[label]) < 200:
                    res.misses[label].append(
                        repr(
                            doc.text[max(0, s - 30) : s] + "[[" + doc.text[s:e] + "]]" + doc.text[e : e + 20]
                        )
                    )
        for a, b, fam in scored:
            overlapping = [label for s, e, label in doc.gold if overlaps((a, b), (s, e))]
            if any(fam in LABEL_FAMILIES.get(label, ()) for label in overlapping):
                res.tp += 1
            elif overlapping:
                res.neutral += 1
            else:
                res.fp += 1
                res.fp_by_family[fam] += 1
                if len(res.fp_examples) < 400:
                    ctx = doc.text[max(0, a - 25) : a] + "[[" + doc.text[a:b] + "]]" + doc.text[b : b + 25]
                    res.fp_examples.append(f"{fam}\t{ctx!r}")
    return res


def prec(res: Result, strict: bool = False) -> float:
    bad = res.fp + (res.neutral if strict else 0)
    return res.tp / (res.tp + bad) if res.tp + bad else 1.0


def recall_total(res: Result) -> tuple[int, int]:
    return sum(v[0] for v in res.recall.values()), sum(v[1] for v in res.recall.values())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--per-set", type=int, default=300)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--examples", type=int, default=15)
    ap.add_argument("--split", default="test", choices=["test", "train"])
    ap.add_argument("--misses", type=int, default=0, help="list this many inkout misses per label")
    args = ap.parse_args()

    docs = load(args.data, args.per_set, args.seed, args.split)
    sources = defaultdict(int)
    for d in docs:
        sources[d.source] += 1
    gold_counts: dict[str, int] = defaultdict(int)
    for d in docs:
        for _, _, label in d.gold:
            gold_counts[label] += 1

    scrubber = Scrubber(regions=["US", "EU", "IN", "UK"])
    ink = [[(f.start, f.end, inkout_family(f.entity)) for f in scrubber.find(d.text)] for d in docs]

    engines = {"default recognizers": build_presidio(False), "+ country recognizers": build_presidio(True)}
    raw: dict[str, list[list[tuple[int, int, str | None, float]]]] = {}
    for name, engine in engines.items():
        raw[name] = [
            [
                (r.start, r.end, presidio_family(r.entity_type), r.score)
                for r in engine.analyze(text=d.text, language="en", score_threshold=0.0)
            ]
            for d in docs
        ]

    setups: dict[str, Result] = {"inkout 0.1 (core)": score(docs, ink)}
    for name, per_doc in raw.items():
        for t in THRESHOLDS:
            hits = [[(s, e, f) for s, e, f, sc in doc if sc >= t] for doc in per_doc]
            setups[f"Presidio {name}, threshold {t}"] = score(docs, hits)

    print("# Public-dataset evaluation\n")
    print(
        f"{len(docs)} documents: "
        + ", ".join(f"{k} {v}" for k, v in sources.items())
        + f". Sampled with seed {args.seed}. Datasets: gretelai/synthetic_pii_finance_multilingual and "
        "gretelai/gretel-pii-masking-en-v1 (both Apache-2.0). Gold labels come from the datasets.\n"
    )
    print("## Summary\n")
    print(
        "| Setup | Recall (mapped labels) | Precision | Precision, neutral hits counted as errors | TP | neutral | FP |"
    )
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for name, r in setups.items():
        hit, total = recall_total(r)
        print(
            f"| {name} | {hit / total:.3f} ({hit}/{total}) | {prec(r):.3f} | {prec(r, True):.3f} "
            f"| {r.tp} | {r.neutral} | {r.fp} |"
        )

    cols = ["inkout 0.1 (core)", "Presidio + country recognizers, threshold 0.5"]
    print("\n## Recall by gold label\n")
    print("| Gold label | Gold spans | inkout | Presidio + country, 0.5 |")
    print("| --- | --- | --- | --- |")
    for label in LABEL_FAMILIES:
        if gold_counts[label]:
            cells = [f"{setups[c].recall[label][0]}/{setups[c].recall[label][1]}" for c in cols]
            print(f"| {label} | {gold_counts[label]} | {cells[0]} | {cells[1]} |")
    print("\n## Recall on checksum-valid gold values only\n")
    print(
        "Card numbers (Luhn), IBANs (mod 97) and routing numbers (ABA) that actually pass their checksum.\n"
    )
    print("| Gold label | Valid gold spans | inkout | Presidio + country, 0.5 |")
    print("| --- | --- | --- | --- |")
    for label in VALIDITY:
        n = setups[cols[0]].valid[label][1]
        if n:
            cells = [f"{setups[c].valid[label][0]}/{setups[c].valid[label][1]}" for c in cols]
            print(f"| {label} | {n} of {gold_counts[label]} | {cells[0]} | {cells[1]} |")
    unmapped = {k: n for k, n in gold_counts.items() if k not in LABEL_FAMILIES}
    print(
        "\nGold labels neither tool is scored on (names, companies, addresses, dates, ids, secrets...): "
        + ", ".join(f"{k} {v}" for k, v in sorted(unmapped.items(), key=lambda x: -x[1]))
        + ".\n"
    )

    ink_res = setups["inkout 0.1 (core)"]
    print("## inkout false positives by family\n")
    print(
        ", ".join(f"{k} {v}" for k, v in sorted(ink_res.fp_by_family.items(), key=lambda x: -x[1])) or "none"
    )
    print(
        f"\nFirst {args.examples} inkout false positives, to check whether the gold labels missed real PII:\n"
    )
    print("```")
    for line in ink_res.fp_examples[: args.examples]:
        print(line)
    print("```")
    if args.misses:
        print("\n## inkout misses (gold spans not found)\n")
        for label, items in ink_res.misses.items():
            print(f"### {label}\n```")
            print("\n".join(items[: args.misses]))
            print("```")


if __name__ == "__main__":
    main()
