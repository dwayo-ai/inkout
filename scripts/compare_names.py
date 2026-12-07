"""Names only: Presidio (spaCy en_core_web_lg) against inkout with the GLiNER backend.

    python scripts/compare_names.py > docs/comparison-names.md

The names are synthetic combinations of common first and last names in Latin and Devanagari
script, put into short sentences in English, German, French, Spanish, Italian, Hinglish and
Hindi. Presidio is run as shipped (English pipeline for every language). The set is small and
hand-written: it shows where each model breaks, it is not a measure of real-world accuracy.
"""

from __future__ import annotations

import random
import statistics
import time
import warnings

warnings.filterwarnings("ignore")

from presidio_analyzer import AnalyzerEngine  # noqa: E402

from inkout import Scrubber  # noqa: E402

LATIN_FIRST = [
    "Priya",
    "Rahul",
    "Anita",
    "Vikram",
    "Meera",
    "Arjun",
    "Sofia",
    "Lukas",
    "Emma",
    "Mateo",
    "Chiara",
    "Pieter",
    "Aoife",
    "James",
    "Olivia",
    "Noah",
    "Hannah",
    "Jean",
    "Lucia",
    "Ravi",
]
LATIN_LAST = [
    "Sharma",
    "Patel",
    "Iyer",
    "Nair",
    "Mehta",
    "Rossi",
    "Müller",
    "Dubois",
    "García",
    "Jansen",
    "Murphy",
    "Smith",
    "Johnson",
    "Brown",
    "Kapoor",
    "Singh",
    "Fischer",
    "Martin",
    "Silva",
    "Byrne",
]
DEVA_FIRST = ["प्रिया", "राहुल", "अनीता", "विक्रम", "मीरा", "अर्जुन", "सुनीता", "अमित", "पूजा", "रोहित"]
DEVA_LAST = ["शर्मा", "वर्मा", "पटेल", "सिंह", "नायर", "मेहता", "गुप्ता", "कुमार", "यादव", "जोशी"]

GROUPS: dict[str, tuple[list[str], bool]] = {
    "English": (
        [
            "Hello, my name is {n} and I need help with my order.",
            "Please send the invoice to {n} by Friday.",
            "Customer: {n}\nIssue: refund request",
            "Thanks for calling, am I speaking with {n}?",
        ],
        False,
    ),
    "German": (
        ["Bitte rufen Sie Herrn {n} unter der Nummer an.", "Frau {n} hat eine Rückerstattung angefordert."],
        False,
    ),
    "French": (
        ["Madame {n} a demandé un remboursement.", "Je m'appelle {n} et je voudrais changer mon adresse."],
        False,
    ),
    "Spanish": (["Hola, soy {n} y quiero cambiar mi dirección.", "El cliente {n} llamó ayer."], False),
    "Italian": (["La signora {n} ha prenotato un tavolo.", "Mi chiamo {n} e vorrei un rimborso."], False),
    "Hinglish (Latin names)": (
        ["Mera naam {n} hai, mujhe refund chahiye.", "{n} ji ka order abhi tak nahi aaya."],
        False,
    ),
    "Hindi (Devanagari names)": (
        ["{n} का मोबाइल नंबर बदलना है।", "नमस्ते, मेरा नाम {n} है और मुझे मदद चाहिए।"],
        True,
    ),
}
NEGATIVES = [
    "Please contact the Berlin office about the Monday report.",
    "The Amazon warehouse in Pune ships orders every Tuesday.",
    "कृपया सोमवार तक रिपोर्ट भेज दें।",
    "Der Bericht über die Lieferung nach Hamburg ist fertig.",
    "Our Python service restarts at midnight after the Kubernetes upgrade.",
    "Le rapport trimestriel est disponible dans le dossier partagé.",
    "El pedido llegará el martes a la oficina de Madrid.",
    "Il contratto con Google scade a dicembre.",
    "Refund processed via Visa on Friday for order 4821.",
    "आपका ऑर्डर पुणे गोदाम से भेज दिया गया है।",
]


def overlap(a: tuple[int, int], b: tuple[int, int]) -> float:
    inter = min(a[1], b[1]) - max(a[0], b[0])
    return 0.0 if inter <= 0 else inter / (max(a[1], b[1]) - min(a[0], b[0]))


def build(per_group: int, seed: int) -> list[tuple[str, str, tuple[int, int] | None]]:
    rng = random.Random(seed)
    docs: list[tuple[str, str, tuple[int, int] | None]] = []
    for group, (templates, devanagari) in GROUPS.items():
        for _ in range(per_group):
            first, last = (DEVA_FIRST, DEVA_LAST) if devanagari else (LATIN_FIRST, LATIN_LAST)
            name = f"{rng.choice(first)} {rng.choice(last)}"
            template = rng.choice(templates)
            start = template.index("{n}")
            text = template.replace("{n}", name)
            docs.append((group, text, (start, start + len(name))))
    for _ in range(per_group):
        docs.append(("No person", rng.choice(NEGATIVES), None))
    return docs


def main() -> None:
    docs = build(60, 2026)
    presidio = AnalyzerEngine()
    ink = Scrubber(regions=(), entities=["PERSON"], ner=True, plugins=False)

    def run_presidio(text: str) -> list[tuple[int, int]]:
        return [
            (r.start, r.end)
            for r in presidio.analyze(text=text, language="en", score_threshold=0.5)
            if r.entity_type == "PERSON"
        ]

    def run_inkout(text: str) -> list[tuple[int, int]]:
        return [(f.start, f.end) for f in ink.find(text)]

    systems = {
        "Presidio (spaCy en_core_web_lg)": run_presidio,
        "inkout + GLiNER (urchade/gliner_multi_pii-v1)": run_inkout,
    }
    print("# Names: Presidio (spaCy) vs inkout with GLiNER\n")
    print(
        f"{len(docs)} synthetic sentences ({sum(1 for d in docs if d[2])} with one name, {sum(1 for d in docs if not d[2])} with none). Threshold 0.5 for Presidio, inkout defaults.\n"
    )
    results: dict[str, dict[str, list[int]]] = {}
    latency: dict[str, float] = {}
    for system, run in systems.items():
        per: dict[str, list[int]] = {}
        times = []
        for group, text, gold in docs:
            started = time.perf_counter()
            found = run(text)
            times.append((time.perf_counter() - started) * 1000)
            tally = per.setdefault(group, [0, 0, 0])  # tp, fp, fn
            matched = False
            for span in found:
                if gold and not matched and overlap(gold, span) >= 0.5:
                    tally[0] += 1
                    matched = True
                else:
                    tally[1] += 1
            if gold and not matched:
                tally[2] += 1
        results[system] = per
        latency[system] = statistics.median(times)
    print(
        "| Group | "
        + " | ".join(f"{s.split(' (')[0]} recall | {s.split(' (')[0]} false alarms" for s in systems)
        + " |"
    )
    print("| --- | " + " | ".join("---|---" for _ in systems) + " |")
    for group in [*GROUPS, "No person"]:
        cells = []
        for system in systems:
            tp, fp, fn = results[system][group]
            recall = "n/a" if group == "No person" else f"{tp}/{tp + fn}"
            cells += [recall, str(fp)]
        print(f"| {group} | " + " | ".join(cells) + " |")
    print()
    for system in systems:
        tp = sum(v[0] for v in results[system].values())
        fp = sum(v[1] for v in results[system].values())
        fn = sum(v[2] for v in results[system].values())
        print(
            f"- **{system}**: recall {tp / (tp + fn):.2f}, precision {tp / (tp + fp):.2f}, median {latency[system]:.0f} ms per sentence"
        )


if __name__ == "__main__":
    main()
