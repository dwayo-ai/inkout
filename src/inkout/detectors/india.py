"""India detectors."""

from __future__ import annotations

import re

from inkout import validators as v
from inkout.detectors.base import Detector, L, R, RegexDetector, Verdict

_D = v.digits_only
_IFSC_NEARBY = r"(?<![A-Za-z0-9])[A-Za-z]{4}0[A-Za-z0-9]{6}(?![A-Za-z0-9])"


def _aadhaar(raw: str) -> Verdict:
    return True if v.in_aadhaar(_D(raw)) else None


def _pan(raw: str) -> Verdict:
    return True if v.in_pan(raw.upper()) else None


def _upi(raw: str) -> Verdict:
    return True if raw.rpartition("@")[2].lower() in v.UPI_HANDLES else None


def _ifsc(raw: str) -> Verdict:
    up = raw.upper()
    if v.in_ifsc(up):
        return True
    return False if v.in_ifsc_format(up) else None


def _account(raw: str) -> Verdict:
    return None if v.all_same(raw) else False


def _phone(raw: str) -> Verdict:
    compact = re.sub(r"[ \-.]", "", raw)
    strong = False
    if compact.startswith("+91"):
        national, strong = compact[3:], True
    elif compact.startswith("0091"):
        national, strong = compact[4:], True
    elif len(compact) == 12 and compact.startswith("91"):
        national = compact[2:]
    elif len(compact) == 11 and compact.startswith("0"):
        national = compact[1:]
    else:
        national = compact
        strong = bool(re.fullmatch(r"[6-9]\d{4}[ \-]\d{5}", raw))
    if not v.in_phone(national) or v.all_same(national):
        return None
    return bool(strong)


def _gstin(raw: str) -> Verdict:
    return True if v.in_gstin(raw.upper()) else None


def _format_only(_: str) -> Verdict:
    return False


IN_DETECTORS: tuple[Detector, ...] = (
    RegexDetector(
        "IN_AADHAAR",
        rf"{L}[2-9]\d{{3}}(?:-\d{{4}}-\d{{4}}| \d{{4}} \d{{4}}|\d{{8}}){R}",
        _aadhaar,
        region="IN",
        label="India",
        fmt="12 digits, first digit 2–9",
        validation="Verhoeff",
        keyword_group="aadhaar",
        weak="ungrouped",
        priority=70,
    ),
    RegexDetector(
        "IN_AADHAAR_MASKED",
        rf"{L}[Xx*]{{4}}[ \-]?[Xx*]{{4}}[ \-]?\d{{4}}{R}",
        lambda raw: True,
        region="IN",
        label="India",
        fmt="XXXX XXXX 1234",
        validation="Format",
        priority=70,
        needs="Xx*",
    ),
    RegexDetector(
        "IN_PAN",
        rf"{L}[A-Za-z]{{5}}\d{{4}}[A-Za-z]{R}",
        _pan,
        region="IN",
        label="India",
        fmt="AAAAA9999A",
        validation="4th char = holder type",
        priority=70,
    ),
    RegexDetector(
        "IN_UPI_ID",
        r"(?<![A-Za-z0-9._\-@])[A-Za-z0-9._\-]{2,64}@[A-Za-z][A-Za-z0-9]{1,24}"
        r"(?![A-Za-z0-9@\-]|\.[A-Za-z0-9])",
        _upi,
        region="IN",
        label="India",
        fmt="handle@psp",
        validation="Known PSP handle list",
        needs="@",
        priority=75,
    ),
    RegexDetector(
        "IN_IFSC",
        rf"{L}[A-Za-z]{{4}}0[A-Za-z0-9]{{6}}{R}",
        _ifsc,
        region="IN",
        label="India",
        fmt="AAAA0XXXXXX",
        validation="Format + bank code list",
        keyword_group="ifsc",
        priority=70,
        needs="digit",
    ),
    RegexDetector(
        "IN_BANK_ACCOUNT",
        rf"{L}\d{{9,18}}{R}",
        _account,
        region="IN",
        label="India",
        fmt="9–18 digits",
        validation='Context (IFSC nearby or "A/c")',
        keyword_group="bank_in",
        extra_context=_IFSC_NEARBY,
        priority=30,
    ),
    RegexDetector(
        "IN_PHONE",
        rf"{L}(?:(?:\+|00)91[ \-.]?|91[ \-.]|0)?[6-9]\d{{4}}[ \-.]?\d{{5}}{R}",
        _phone,
        region="IN",
        label="India",
        fmt="+91 / 0 + 10 digits starting 6–9",
        validation="Format",
        keyword_group="phone",
        priority=60,
    ),
    RegexDetector(
        "IN_GSTIN",
        rf"{L}\d{{2}}[A-Za-z]{{5}}\d{{4}}[A-Za-z][1-9A-Za-z]Z[0-9A-Za-z]{R}",
        _gstin,
        region="IN",
        label="India",
        fmt="15 chars",
        validation="State code + embedded PAN + check char",
        priority=75,
    ),
    RegexDetector(
        "IN_PIN_CODE",
        rf"{L}[1-9]\d{{5}}{R}",
        _format_only,
        region="IN",
        label="India",
        tier="P1",
        fmt="6 digits",
        validation="Context",
        keyword_group="pin",
        priority=20,
    ),
    RegexDetector(
        "IN_VOTER_ID",
        rf"{L}[A-Z]{{3}}\d{{7}}{R}",
        _format_only,
        region="IN",
        label="India",
        tier="P1",
        fmt="3 letters + 7 digits",
        validation="Context",
        keyword_group="voter",
        priority=40,
    ),
    RegexDetector(
        "IN_PASSPORT",
        rf"{L}[A-PR-WY][1-9]\d{{6}}{R}",
        _format_only,
        region="IN",
        label="India",
        tier="P1",
        fmt="Letter + 7 digits",
        validation="Context",
        keyword_group="passport",
        priority=40,
    ),
    RegexDetector(
        "IN_ABHA",
        rf"{L}(?:\d{{2}}-\d{{4}}-\d{{4}}-\d{{4}}|\d{{14}}){R}",
        _format_only,
        region="IN",
        label="India",
        tier="P1",
        fmt="14-digit health ID",
        validation="Context",
        keyword_group="abha",
        priority=40,
    ),
)
