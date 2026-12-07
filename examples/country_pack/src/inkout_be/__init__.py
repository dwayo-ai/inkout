"""Belgium national register number (Rijksregisternummer) as an inkout country pack.

This is the template for "add a country": a validator, a RegexDetector, and an entry point.
"""

from __future__ import annotations

import datetime

from inkout.detectors import Detector, RegexDetector
from inkout.detectors.base import L, R


def be_nrn(digits: str) -> bool:
    """11 digits: yymmdd, a 3-digit counter and a 2-digit check = 97 - (first nine mod 97).
    People born in 2000 or later are checked with a leading 2 on the nine digits."""
    if len(digits) != 11 or not digits.isdigit() or int(digits[2:4]) > 12 or int(digits) == 0:
        return False
    body, check = int(digits[:9]), int(digits[9:])
    if 97 - body % 97 == check:
        return True
    born_2000s = int(digits[:2]) <= datetime.date.today().year % 100
    return born_2000s and 97 - (2_000_000_000 + body) % 97 == check


def _validate(raw: str) -> bool | None:
    digits = "".join(c for c in raw if c.isdigit())
    return True if be_nrn(digits) else None


def detectors() -> list[Detector]:
    return [
        RegexDetector(
            "BE_NRN",
            rf"{L}\d{{2}}[.\- ]?\d{{2}}[.\- ]?\d{{2}}[.\- ]?\d{{3}}[.\- ]?\d{{2}}{R}",
            _validate,
            region="EU",
            label="Belgium",
            fmt="11 digits (yy.mm.dd-ccc.kk)",
            validation="Mod-97 check",
            keyword_group="",
            weak="ungrouped",
        )
    ]
