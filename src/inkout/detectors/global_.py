"""Detectors that apply in every region."""

from __future__ import annotations

import datetime
import ipaddress
import re
from collections.abc import Iterator

from inkout import validators as v
from inkout.detectors.base import Detector, L, Match, R, RegexDetector, Verdict

# ---------------------------------------------------------------- email


def _email(raw: str) -> Verdict:
    local, _, domain = raw.rpartition("@")
    if not local or local.startswith(".") or local.endswith(".") or ".." in local:
        return None
    if ".." in domain or len(domain) > 253:
        return None
    return True


EMAIL = RegexDetector(
    "EMAIL_ADDRESS",
    r"(?<![\w.%+\-])[\w.%+\-]{1,64}@(?:[^\W_](?:(?!_)[\w\-]{0,61}"
    r"[^\W_])?\.)+[^\W\d_]{2,24}(?![\w\-])",
    _email,
    fmt="RFC 5322 subset",
    validation="Format",
    needs="@",
)

# ---------------------------------------------------------------- credit card


def _card(raw: str) -> Verdict:
    return True if v.credit_card(v.digits_only(raw)) else None


CREDIT_CARD = RegexDetector(
    "CREDIT_CARD",
    rf"{L}(?:\d[ \-./]?){{12,18}}\d{R}",
    _card,
    fmt="13–19 digits",
    validation="Luhn + issuer prefix and length",
    keyword_group="card",
    weak="ungrouped",
    weak_score=0.75,
    priority=70,
)

# ---------------------------------------------------------------- IBAN


class IBANDetector(Detector):
    entity = "IBAN_CODE"
    fmt = "Country code + 2 check digits + BBAN"
    validation = "Mod-97 + per-country length"
    keyword_group = "iban"
    priority = 80
    needs = "digit"
    _head = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}\d{2}(?=[ A-Z0-9])")
    patterns = (_head,)

    def find(self, text: str) -> Iterator[Match]:
        n = len(text)
        for m in self._head.finditer(text):
            length = v.IBAN_LENGTHS.get(m.group(0)[:2])
            if length is None:
                continue
            i = m.start()
            j, count, last = i, 0, i
            while j < n and count < length:
                ch = text[j]
                if ch.isascii() and ch.isalnum():
                    count += 1
                    last = j + 1
                elif not (ch == " " and j + 1 < n and text[j + 1].isascii() and text[j + 1].isalnum()):
                    break
                j += 1
            if count != length or (last < n and text[last].isascii() and text[last].isalnum()):
                continue
            compact = text[i:last].replace(" ", "")
            if compact == compact.upper() and v.iban(compact):
                yield i, last, True

    def all_patterns(self) -> tuple[re.Pattern[str], ...]:
        return (self._head,)


IBAN = IBANDetector()

# ---------------------------------------------------------------- international phone

# Country calling codes (E.164). Longest prefix of one to three digits is matched.
_CC = frozenset(
    ["1", "7", "20", "27", "30", "31", "32", "33", "34", "36", "39", "40", "41", "43", "44", "45", "46", "47", "48", "49", "51", "52", "53", "54", "55", "56", "57", "58", "60", "61", "62", "63", "64", "65", "66", "81", "82", "84", "86", "90", "91", "92", "93", "94", "95", "98"]
    + [str(n) for n in (*range(210, 224), *range(224, 259), *range(260, 270), 290, 291, 297, 298,
                        299, *range(350, 360), *range(370, 390), 420, 421, 423, *range(500, 510),
                        *range(590, 600), *range(670, 700), 850, 852, 853, 855, 856, 880, 886,
                        *range(960, 978), *range(992, 999))]
)  # fmt: skip
# Total digits including the country code, for the countries we know well.
_CC_LENGTH: dict[str, tuple[int, int]] = {
    "49": (11, 15), "33": (11, 11), "31": (11, 11), "34": (11, 11), "39": (11, 13),
    "353": (11, 12), "44": (12, 12), "1": (11, 11), "91": (12, 12),
}  # fmt: skip


def _intl_phone(raw: str) -> Verdict:
    d = v.digits_only(raw)
    if not 8 <= len(d) <= 15 or v.all_same(d):
        return None
    for size in (3, 2, 1):
        cc = d[:size]
        if cc in _CC:
            low, high = _CC_LENGTH.get(cc, (8, 15))
            return True if low <= len(d) <= high else None
    return None


PHONE_INTL = RegexDetector(
    "PHONE_NUMBER",
    rf"(?<![A-Za-z0-9+])\+[ ]?(?:\d[ \-.()]?){{6,14}}\d{R}",
    _intl_phone,
    fmt="E.164 and national formats",
    validation="Country calling code and length (see US, India and EU rows)",
    keyword_group="phone",
    priority=40,
    needs="+",
)

# ---------------------------------------------------------------- IP address


def _ipv4(raw: str) -> Verdict:
    try:
        ip = ipaddress.IPv4Address(raw)
    except ValueError:
        return None
    return None if ip.is_loopback or ip.is_unspecified else True


def _ipv6(raw: str) -> Verdict:
    if raw.count(":") < 3:
        return None
    try:
        ip = ipaddress.IPv6Address(raw)
    except ValueError:
        return None
    return None if ip.is_loopback or ip.is_unspecified else True


IPV4 = RegexDetector(
    "IP_ADDRESS",
    r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?!\w|\.\d)",
    _ipv4,
    fmt="IPv4 / IPv6",
    validation="Parse",
    needs=".",
)
IPV6 = RegexDetector(
    "IP_ADDRESS",
    r"(?<![\w:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?!\w)(?!:[0-9A-Fa-f:])",
    _ipv6,
    fmt="IPv4 / IPv6",
    validation="Parse",
    needs=":",
)

# ---------------------------------------------------------------- API keys

API_KEY = RegexDetector(
    "API_KEY",
    r"(?<![A-Za-z0-9_\-])(?:sk-ant-[A-Za-z0-9_\-]{20,200}|sk-(?:proj-)?[A-Za-z0-9_\-]{20,200}"
    r"|AKIA[0-9A-Z]{16}|ASIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36,255}"
    r"|github_pat_[A-Za-z0-9_]{22,255}|xox[baprs]-[A-Za-z0-9\-]{10,200}"
    r"|AIza[0-9A-Za-z_\-]{35}|[sr]k_(?:live|test)_[0-9A-Za-z]{16,99}"
    r"|SG\.[A-Za-z0-9_\-]{16,100}\.[A-Za-z0-9_\-]{16,100}|hf_[A-Za-z0-9]{30,100})"
    r"(?![A-Za-z0-9_\-])",
    lambda raw: True,
    tier="P1",
    fmt="Known prefixes (sk-, AKIA, ghp_ …)",
    validation="Prefix + length",
    needs="",
    priority=90,
)

# ---------------------------------------------------------------- date of birth

_MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
_DATE_PATTERN = (
    r"(?<![A-Za-z0-9])(?:"
    r"\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}"
    r"|\d{4}[/.\-]\d{1,2}[/.\-]\d{1,2}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?[ ]+(?:{_MONTHS})[a-z]*\.?,?[ ]+\d{{4}}"
    rf"|(?:{_MONTHS})[a-z]*\.?[ ]+\d{{1,2}}(?:st|nd|rd|th)?,?[ ]+\d{{4}}"
    r")(?![A-Za-z0-9])"
)
_YEAR_MAX = datetime.date.today().year


def _plausible(day: int, month: int, year: int) -> bool:
    if year < 100:
        year += 1900 if year > _YEAR_MAX % 100 else 2000
    return 1900 <= year <= _YEAR_MAX and 1 <= month <= 12 and 1 <= day <= 31


def _dob(raw: str) -> Verdict:
    m = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{2,4})", raw)
    if m:
        a, b, y = int(m[1]), int(m[2]), int(m[3])
        # dd/mm/yyyy or mm/dd/yyyy: either reading is enough
        return False if _plausible(a, b, y) or _plausible(b, a, y) else None
    m = re.fullmatch(r"(\d{4})[/.\-](\d{1,2})[/.\-](\d{1,2})", raw)
    if m:
        return False if _plausible(int(m[3]), int(m[2]), int(m[1])) else None
    m = re.search(r"(\d{4})", raw)
    return False if m and 1900 <= int(m[1]) <= _YEAR_MAX else None


DATE_OF_BIRTH = RegexDetector(
    "DATE_OF_BIRTH",
    _DATE_PATTERN,
    _dob,
    tier="P1",
    fmt="Dates",
    validation='Context ("DOB", "born")',
    keyword_group="dob",
    neg_exempt=True,
    flags=re.IGNORECASE,
)

GLOBAL_DETECTORS: tuple[Detector, ...] = (
    EMAIL, CREDIT_CARD, IBAN, PHONE_INTL, IPV4, IPV6, API_KEY, DATE_OF_BIRTH,
)  # fmt: skip
