"""Context keywords per entity group and language.

Languages: English, romanised Hindi (hi-Latn), German, French, Dutch, Spanish, Italian.
Matching is case-insensitive and ignores punctuation, so "a/c" matches "A/C" and "a c".
"""

from __future__ import annotations

import re
from functools import cache

WINDOW = 40  # characters on each side of a match

KEYWORDS: dict[str, tuple[str, ...]] = {
    "phone": (
        "phone",
        "mobile",
        "mob",
        "cell",
        "tel",
        "telephone",
        "call",
        "whatsapp",
        "mobile no",
        "phone no",
        "contact",
        "contact no",
        "contact number",
        "mobile number",
        "telefon",
        "handy",
        "rufnummer",
        "mobil",
        "téléphone",
        "portable",
        "tél",
        "appeler",
        "telefoon",
        "telefoonnummer",
        "telefonnummer",
        "handynummer",
        "mobilnummer",
        "telefono",
        "mobiel",
        "bel",
        "teléfono",
        "móvil",
        "celular",
        "llamar",
        "cellulare",
        "telefonino",
        "chiama",
    ),
    "aadhaar": (
        "aadhaar",
        "aadhar",
        "adhaar",
        "adhar",
        "uidai",
        "uid",
        "aadhaar no",
        "aadhar card",
    ),
    "pan": ("pan", "pan card", "pan no", "permanent account number", "income tax"),
    "bank_in": (
        "a/c",
        "acct",
        "account",
        "account no",
        "account number",
        "khata",
        "bank",
        "ifsc",
        "savings",
        "current account",
        "beneficiary",
        "neft",
        "rtgs",
        "imps",
        "bank khata",
    ),
    "ifsc": ("ifsc", "ifs code", "branch", "bank"),
    "gst": ("gst", "gstin", "gst no", "gst number", "tax invoice"),
    "ssn": ("ssn", "social security", "social security number", "ss#", "ss no"),
    "itin": ("itin", "taxpayer identification", "individual taxpayer"),
    "ein": (
        "ein",
        "fein",
        "employer identification",
        "tax id",
        "federal tax",
        "tax identification",
    ),
    "routing": ("routing", "aba", "rtn", "routing number", "wire", "ach", "transit"),
    "passport": (
        "passport",
        "passport no",
        "passport number",
        "reisepass",
        "passeport",
        "paspoort",
        "pasaporte",
        "passaporto",
    ),
    "card": (
        "card",
        "credit card",
        "debit card",
        "cc",
        "visa",
        "mastercard",
        "amex",
        "rupay",
        "kreditkarte",
        "carte bancaire",
        "carte",
        "creditcard",
        "tarjeta",
        "carta",
    ),
    "vat": (
        "vat",
        "vat number",
        "vat id",
        "gst",
        "ust-id",
        "ustid",
        "umsatzsteuer",
        "mwst",
        "tva",
        "n° tva",
        "numéro de tva",
        "btw",
        "btw-nummer",
        "btw nummer",
        "iva",
        "partita iva",
        "p.iva",
        "nif",
        "cif",
    ),
    "de_tax": (
        "steuer-id",
        "steuerid",
        "steueridentifikationsnummer",
        "steuernummer",
        "idnr",
        "tax id",
        "tax identification",
        "identifikationsnummer",
    ),
    "nir": (
        "sécurité sociale",
        "securite sociale",
        "nir",
        "numéro de sécu",
        "n° sécu",
        "insee",
        "social security",
        "carte vitale",
        "sécu",
    ),
    "bsn": ("bsn", "burgerservicenummer", "sofi", "sofinummer", "sofi-nummer"),
    "hr_oib": (
        "oib",
        "osobni identifikacijski broj",
        "osobni identifikacijski broj (oib)",
        "personal identification number",
    ),
    "es_id": (
        "dni",
        "nie",
        "nif",
        "documento nacional",
        "número de identidad",
        "identidad",
        "documento de identidad",
        "tarjeta de residencia",
    ),
    "it_cf": ("codice fiscale", "cf", "c.f.", "fiscal code", "tessera sanitaria"),
    "ie_pps": ("pps", "ppsn", "personal public service", "pps number"),
    "nhs": ("nhs", "nhs number", "health number"),
    "nino": ("nino", "national insurance", "ni number", "ni no"),
    "dob": (
        "dob",
        "d.o.b",
        "date of birth",
        "birth date",
        "birthdate",
        "born",
        "birthday",
        "janm tithi",
        "janmatithi",
        "janam tithi",
        "janmdin",
        "geboren",
        "geburtsdatum",
        "geb",
        "geburtstag",
        "né le",
        "née le",
        "date de naissance",
        "naissance",
        "geboortedatum",
        "geboren op",
        "fecha de nacimiento",
        "nacido",
        "nacimiento",
        "cumpleaños",
        "nato il",
        "nata il",
        "data di nascita",
        "nato",
        "nata",
    ),
    "pin": (
        "pin",
        "pincode",
        "pin code",
        "postal code",
        "postcode",
        "zip",
        "zip code",
        "area code",
    ),
    "mbi": ("medicare", "mbi", "beneficiary identifier", "medicare number"),
    "voter": ("voter", "epic", "election card", "voter id", "election commission"),
    "abha": ("abha", "health id", "ayushman", "health account", "abdm"),
    "iban": (
        "iban",
        "account",
        "bank",
        "konto",
        "bankverbindung",
        "compte",
        "rib",
        "rekening",
        "cuenta",
        "conto",
        "swift",
        "bic",
    ),
}


@cache
def compile_keywords(words: tuple[str, ...]) -> re.Pattern[str] | None:
    if not words:
        return None
    alternatives = []
    for word in sorted(set(words), key=len, reverse=True):
        tokens = [re.escape(t) for t in re.split(r"[\W_]+", word.lower()) if t]
        if tokens:
            alternatives.append(r"[\W_]*".join(tokens))
    pattern = r"(?<!\w)(?:" + "|".join(alternatives) + r")(?!\w)"
    return re.compile(pattern, re.IGNORECASE)


def has_context(
    text: str,
    start: int,
    end: int,
    words: re.Pattern[str] | None,
    extra: re.Pattern[str] | None,
    window: int = WINDOW,
) -> bool:
    """True if a keyword (or the extra pattern) appears within ``window`` characters."""
    # a keyword on another line does not describe this value
    before = text[max(0, start - window) : start].rpartition("\n")[2]
    after = text[end : end + window].partition("\n")[0]
    for pattern in (words, extra):
        if pattern is not None and (pattern.search(before) or pattern.search(after)):
            return True
    return False
