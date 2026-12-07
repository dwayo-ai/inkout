"""United States detectors."""

from __future__ import annotations

import re

from inkout import validators as v
from inkout.detectors.base import Detector, L, R, RegexDetector, Verdict

_D = v.digits_only


def _ssn(raw: str) -> Verdict:
    return True if v.us_ssn(_D(raw)) else None


def _itin(raw: str) -> Verdict:
    return True if v.us_itin(_D(raw)) else None


def _ein(raw: str) -> Verdict:
    return True if v.us_ein(_D(raw)) else None


def _routing(raw: str) -> Verdict:
    return True if v.aba_routing(raw) else None


def _phone(raw: str) -> Verdict:
    compact = re.sub(r"[^\d+]", "", raw)
    d = compact.lstrip("+")
    if len(d) == 11 and d[0] == "1":
        d = d[1:]
    if not v.us_phone(d):
        return None
    # "563 212 2336" is also how NHS numbers are written, so spaces alone need context
    return bool(re.search(r"[()+\-.]", raw))


def _passport(raw: str) -> Verdict:
    return None if v.all_same(_D(raw)) else False


_MBI_L = "AC-HJKMNP-RT-Y"

US_DETECTORS: tuple[Detector, ...] = (
    RegexDetector(
        "US_SSN",
        rf"{L}(?:\d{{3}}-\d{{2}}-\d{{4}}|\d{{3}} \d{{2}} \d{{4}}|\d{{9}}){R}",
        _ssn,
        region="US",
        label="US",
        fmt="3-2-4 digits",
        validation="Reject area 000/666/900–999, group 00, serial 0000",
        keyword_group="ssn",
        weak="ungrouped",
        priority=60,
    ),
    RegexDetector(
        "US_ITIN",
        rf"{L}9\d{{2}}(?:-\d{{2}}-\d{{4}}| \d{{2}} \d{{4}}|\d{{6}}){R}",
        _itin,
        region="US",
        label="US",
        fmt="9XX-XX-XXXX",
        validation="Valid group ranges",
        keyword_group="itin",
        weak="ungrouped",
        priority=60,
    ),
    RegexDetector(
        "US_EIN",
        rf"{L}\d{{2}}-\d{{7}}{R}",
        _ein,
        region="US",
        label="US",
        fmt="XX-XXXXXXX",
        validation="Valid IRS prefix list",
        keyword_group="ein",
        weak="always",
        priority=55,
    ),
    RegexDetector(
        "US_ROUTING",
        rf"{L}\d{{9}}{R}",
        _routing,
        region="US",
        label="US",
        fmt="9 digits",
        validation="ABA 3-7-1 checksum",
        keyword_group="routing",
        weak="always",
        priority=50,
    ),
    RegexDetector(
        "US_PHONE",
        rf"{L}(?:\+?1[ \-.]?)?(?:\([2-9]\d{{2}}\)[ \-.]?|[2-9]\d{{2}}[ \-.]?)[2-9]\d{{2}}[ \-.]?\d{{4}}{R}",
        _phone,
        region="US",
        label="US",
        fmt="NANP",
        validation="Area/exchange rules",
        keyword_group="phone",
        weak="ungrouped",
        priority=60,
    ),
    RegexDetector(
        "US_PASSPORT",
        rf"{L}[A-Z]?\d{{8,9}}{R}",
        _passport,
        region="US",
        label="US",
        tier="P1",
        fmt="9 alphanumeric",
        validation="Context",
        keyword_group="passport",
        priority=20,
    ),
    RegexDetector(
        "US_MBI",
        rf"{L}[1-9][{_MBI_L}][{_MBI_L}0-9]\d-?[{_MBI_L}][{_MBI_L}0-9]\d-?[{_MBI_L}]{{2}}\d{{2}}{R}",
        lambda raw: True,
        region="US",
        label="US",
        tier="P1",
        fmt="11-char Medicare ID",
        validation="Position rules",
        keyword_group="mbi",
        priority=60,
        needs="digit",
    ),
)
