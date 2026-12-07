"""ReDoS check on every regex the library compiles.

Each pattern runs on adversarial inputs (long runs that almost match, repeated separators,
nested brackets). A pattern that backtracks catastrophically takes seconds on these; ours
must finish in a small fraction of a second.
"""

from __future__ import annotations

import time

import pytest

from inkout import Scrubber, Vault
from inkout.context import KEYWORDS, compile_keywords
from inkout.detectors import builtin_detectors
from inkout.detectors import negatives as neg
from inkout.restore import _pattern

N = 20_000
LIMIT_SECONDS = 0.5

ADVERSARIAL = {
    "digits": "1" * N,
    "digits_sp": "1 " * (N // 2),
    "digits_dash": "1-" * (N // 2),
    "digits_dot": "1." * (N // 2),
    "near_card": "4111 " * 4000 + "x",
    "near_iban": "DE89 " + "3704 " * 4000,
    "letters": "a" * N,
    "upper_digits": "A1" * (N // 2),
    "mixed": "A1b2 " * 4000,
    "at_signs": "a@" * (N // 2),
    "email_like": "a.b@" * 5000,
    "email_labels": "a@" + "b." * 8000,
    "plus_digits": "+" + "1 " * (N // 2),
    "colons": ":" * N,
    "hex_colons": "ab:" * 6000,
    "brackets": "<[(" * 6000,
    "placeholders": "<IN_PAN_1" * 2000,
    "spaces": " " * N,
    "newlines": "9\n" * (N // 2),
    "almost_aadhaar": ("2345 6789 012" + "x") * 1500,
    "dates": "12/12/" * 3000,
    "dobs": "1/1/1 " * 3000,
    "long_word_digits": "x" * 5000 + "1" * 5000,
    "xxxx": "XXXX " * 4000,
    "unicode_digits": "٣" * 5000 + "१" * 5000,
}


def timed(fn: object, text: str) -> float:
    start = time.perf_counter()
    fn(text)  # type: ignore[operator]
    return time.perf_counter() - start


def patterns() -> list[tuple[str, object]]:
    found: list[tuple[str, object]] = []
    for det in builtin_detectors():
        for i, p in enumerate(det.all_patterns()):
            found.append((f"{det.entity}[{i}]", p))
    for i, p in enumerate(neg.all_patterns()):
        found.append((f"negatives[{i}]", p))
    for group, words in KEYWORDS.items():
        found.append((f"context:{group}", compile_keywords(tuple(words))))
    vault = Vault()
    for entity in ("IN_PAN", "EMAIL_ADDRESS", "US_SSN", "PERSON"):
        vault.put(entity, "x")
    found.append(("restore", _pattern(vault)))
    return found


@pytest.mark.parametrize(("name", "pattern"), patterns(), ids=[n for n, _ in patterns()])
def test_pattern_does_not_backtrack(name: str, pattern: object) -> None:
    for label, text in ADVERSARIAL.items():
        elapsed = timed(lambda t: list(pattern.finditer(t)), text)  # type: ignore[attr-defined]
        assert elapsed < LIMIT_SECONDS, f"{name} took {elapsed:.2f}s on {label}"


def test_whole_pipeline_is_fast_on_adversarial_input() -> None:
    s = Scrubber(regions=("US", "EU", "IN", "UK"), plugins=False)
    for label, text in ADVERSARIAL.items():
        elapsed = timed(s.redact, text)
        assert elapsed < 3.0, f"redact took {elapsed:.2f}s on {label}"


def test_detector_registry_is_covered() -> None:
    names = {name.split("[")[0] for name, _ in patterns()}
    assert {d.entity for d in builtin_detectors()} <= names
