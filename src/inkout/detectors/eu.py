"""EU member state and UK detectors."""

from __future__ import annotations

import re
from collections.abc import Iterator

from inkout import validators as v
from inkout.detectors.base import Detector, L, Match, R, RegexDetector, Verdict

_D = v.digits_only
_LOW = "0-9LMNPQRSTUVlmnpqrstuv"  # digit or omocodia letter

# ---------------------------------------------------------------- VAT

_EU_PREFIXES = "AT|BE|BG|CY|CZ|DE|DK|EE|EL|ES|FI|FR|HR|HU|IE|IT|LT|LU|LV|MT|NL|PL|PT|RO|SE|SI|SK"


def _vat(raw: str) -> Verdict:
    compact = re.sub(r"[ .\-]", "", raw)
    cc, body = compact[:2], compact[2:]
    if cc == "DE":
        return True if v.de_vat(body) else None
    if cc == "FR":
        if v.fr_vat(body):
            return True
        return False if re.fullmatch(r"[A-HJ-NP-Z0-9]{2}\d{9}", body) and not body[:2].isdigit() else None
    if cc == "NL":
        m = re.fullmatch(r"(\d{9})B(\d{2})", body)
        if not m or m[2] == "00":
            return None
        return bool(v.nl_bsn(m[1]))
    if cc == "ES":
        return True if v.es_nif(body) else None
    if cc == "IT":
        return True if v.it_vat(body) else None
    if cc == "IE":
        return True if v.ie_ppsn(body) else None
    pattern = v.EU_VAT_FORMATS.get(cc)
    return False if pattern and re.fullmatch(pattern, body) else None


EU_VAT = RegexDetector(
    "EU_VAT",
    rf"{L}(?:{_EU_PREFIXES})(?:[ .\-]?[A-Z0-9]){{8,12}}{R}",
    _vat,
    region="EU",
    label="EU",
    fmt="Country prefix + national format",
    validation="Per-country checksum (DE, FR, NL, ES, IT, IE first)",
    keyword_group="vat",
    weak="none",
    priority=75,
)

# ---------------------------------------------------------------- national IDs


def _de_tax(raw: str) -> Verdict:
    return True if v.de_tax_id(_D(raw)) else None


def _nir(raw: str) -> Verdict:
    return True if v.fr_nir(re.sub(r"[ .]", "", raw).upper()) else None


def _bsn(raw: str) -> Verdict:
    return True if v.nl_bsn(_D(raw)) else None


def _nif(raw: str) -> Verdict:
    return True if v.pt_nif(_D(raw)) else None


def _pesel(raw: str) -> Verdict:
    return True if v.pl_pesel(raw) else None


def _dni(raw: str) -> Verdict:
    return True if v.es_dni(re.sub(r"[ \-]", "", raw).upper()) else None


def _nie(raw: str) -> Verdict:
    return True if v.es_nie(re.sub(r"[ \-]", "", raw).upper()) else None


def _cf(raw: str) -> Verdict:
    return True if v.it_fiscal_code(raw.upper()) else None


def _pps(raw: str) -> Verdict:
    return True if v.ie_ppsn(raw.upper()) else None


def _nino(raw: str) -> Verdict:
    return True if v.uk_nino(raw.replace(" ", "").upper()) else None


def _nhs(raw: str) -> Verdict:
    return True if v.uk_nhs(_D(raw)) else None


# ---------------------------------------------------------------- national phone formats


class EUNationalPhone(Detector):
    """National-format phone numbers for DE, FR, NL, ES, IT and IE.

    International (+CC) numbers are handled by the global phone detector. French numbers
    have a rigid shape and count on their own; the others need a nearby keyword.
    """

    entity = "PHONE_NUMBER"
    region = "EU"
    label = "EU"
    fmt = "National formats (DE, FR, NL, ES, IT, IE)"
    validation = "Country rules; context except FR"
    keyword_group = "phone"
    priority = 45
    weak = "ungrouped"

    _B = r"(?<![A-Za-z0-9+])"
    _FORMS: tuple[tuple[re.Pattern[str], bool], ...] = (
        (
            re.compile(_B + rf"0[1-9](?:(?P<s>[ .\-])\d{{2}}(?:(?P=s)\d{{2}}){{3}}|\d{{8}}){R}"),
            True,
        ),  # FR
        (re.compile(_B + rf"0\d{{2,4}}[ /\-]\d{{3,5}}[ \-]?\d{{2,6}}{R}"), False),  # DE
        (re.compile(_B + rf"0(?:6[ \-]?\d{{8}}|[1-9]\d{{1,2}}[ \-]?\d{{6,7}}){R}"), False),  # NL
        (re.compile(_B + rf"[6-9]\d{{2}}[ \-]?\d{{3}}[ \-]?\d{{3}}{R}"), False),  # ES
        (re.compile(_B + rf"3\d{{2}}[ \-]?\d{{3}}[ \-]?\d{{3,4}}{R}"), False),  # IT mobile
        (
            re.compile(_B + rf"0(?:8\d[ \-]?\d{{3}}[ \-]?\d{{4}}|[1-9]\d?[ \-]?\d{{3}}[ \-]?\d{{3,4}}){R}"),
            False,
        ),  # IE
    )
    patterns = tuple(p for p, _ in _FORMS)

    def find(self, text: str) -> Iterator[Match]:
        for pattern, structured in self._FORMS:
            for m in pattern.finditer(text):
                if not v.all_same(_D(m.group(0))):
                    yield m.start(), m.end(), structured

    def all_patterns(self) -> tuple[re.Pattern[str], ...]:
        return self.patterns


EU_DETECTORS: tuple[Detector, ...] = (
    EU_VAT,
    RegexDetector(
        "DE_TAX_ID",
        rf"{L}(?:\d{{2}}(?: \d{{3}}){{3}}|\d{{11}}){R}",
        _de_tax,
        region="EU",
        label="Germany",
        fmt="11 digits",
        validation="ISO 7064 Mod 11,10",
        keyword_group="de_tax",
        weak="ungrouped",
        priority=65,
    ),
    RegexDetector(
        "FR_NIR",
        rf"{L}[12][ .]?\d{{2}}[ .]?\d{{2}}[ .]?(?:\d{{2}}|2[ABab])[ .]?\d{{3}}[ .]?\d{{3}}[ .]?\d{{2}}{R}",
        _nir,
        region="EU",
        label="France",
        fmt="15 digits (13 + key)",
        validation="Key = 97 − (number mod 97)",
        keyword_group="nir",
        priority=70,
    ),
    RegexDetector(
        "NL_BSN",
        rf"{L}(?:\d{{3}}[ .\-]\d{{3}}[ .\-]\d{{3}}|\d{{9}}){R}",
        _bsn,
        region="EU",
        label="Netherlands",
        fmt="9 digits",
        validation="11-proef",
        keyword_group="bsn",
        weak="ungrouped",
        priority=60,
    ),
    RegexDetector(
        "PT_NIF",
        rf"{L}(?:\d{{3}}[ .\-]\d{{3}}[ .\-]\d{{3}}|\d{{9}}){R}",
        _nif,
        region="EU",
        label="Portugal",
        fmt="9 digits",
        validation="Mod-11 check digit",
        keyword_group="pt_nif",
        weak="ungrouped",
        priority=60,
    ),
    RegexDetector(
        "PL_PESEL",
        rf"{L}\d{{11}}{R}",
        _pesel,
        region="EU",
        label="Poland",
        fmt="11 digits (date of birth + serial + check)",
        validation="Date and mod-10 check digit; context required",
        keyword_group="pl_pesel",
        weak="always",
        priority=60,
    ),
    RegexDetector(
        "ES_DNI",
        rf"{L}\d{{8}}[ \-]?[A-Za-z]{R}",
        _dni,
        region="EU",
        label="Spain",
        fmt="8 digits + letter",
        validation="Mod-23 letter",
        keyword_group="es_id",
        priority=65,
    ),
    RegexDetector(
        "ES_NIE",
        rf"{L}[XYZxyz]\d{{7}}[ \-]?[A-Za-z]{R}",
        _nie,
        region="EU",
        label="Spain",
        fmt="X-Y-Z + 7 digits + letter",
        validation="Mod-23 letter",
        keyword_group="es_id",
        priority=65,
    ),
    RegexDetector(
        "IT_FISCAL_CODE",
        rf"{L}[A-Za-z]{{6}}[{_LOW}]{{2}}[ABCDEHLMPRSTabcdehlmprst][{_LOW}]{{2}}[A-Za-z][{_LOW}]{{3}}[A-Za-z]{R}",
        _cf,
        region="EU",
        label="Italy",
        fmt="16 chars",
        validation="Check character",
        keyword_group="it_cf",
        priority=70,
        needs="",
    ),
    RegexDetector(
        "IE_PPSN",
        rf"{L}\d{{7}}[A-Wa-w][A-Ia-iWw]?{R}",
        _pps,
        region="EU",
        label="Ireland",
        fmt="7 digits + 1–2 letters",
        validation="Weighted mod-23",
        keyword_group="ie_pps",
        priority=60,
    ),
    EUNationalPhone(),
    RegexDetector(
        "UK_NINO",
        rf"{L}[A-Za-z]{{2}}(?: ?\d{{2}}){{3}} ?[A-Da-d]{R}",
        _nino,
        region="UK",
        label="UK",
        tier="P1",
        fmt="AA999999A",
        validation="Prefix rules",
        keyword_group="nino",
        priority=65,
    ),
    RegexDetector(
        "UK_NHS",
        rf"{L}\d{{3}}[ \-]?\d{{3}}[ \-]?\d{{4}}{R}",
        _nhs,
        region="UK",
        label="UK",
        tier="P1",
        fmt="10 digits",
        validation="Mod-11",
        keyword_group="nhs",
        weak="ungrouped",
        priority=55,
    ),
)
