"""Checksum and rule validators.

Every function takes a string that has already been normalised (ASCII digits, no
separators unless noted) and returns a bool. The ``*_check`` helpers compute the
check digit or character; the benchmark generator uses them to build valid values.
"""

from __future__ import annotations

import re

_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)
_VERHOEFF_INV = (0, 4, 3, 2, 1, 5, 6, 7, 8, 9)


def is_ascii_digits(s: str) -> bool:
    return s.isascii() and s.isdigit()


def digits_only(s: str) -> str:
    return "".join(ch for ch in s if "0" <= ch <= "9")


def all_same(s: str) -> bool:
    return len(s) > 1 and len(set(s)) == 1


# ---------------------------------------------------------------- generic checksums


def luhn(number: str) -> bool:
    if len(number) < 2 or not is_ascii_digits(number):
        return False
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = ord(ch) - 48
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def luhn_check_digit(payload: str) -> str:
    """Digit to append to ``payload`` so the result passes ``luhn``."""
    total = 0
    for i, ch in enumerate(reversed(payload)):
        d = ord(ch) - 48
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def verhoeff(number: str) -> bool:
    if len(number) < 2 or not is_ascii_digits(number):
        return False
    c = 0
    for i, ch in enumerate(reversed(number)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][ord(ch) - 48]]
    return c == 0


def verhoeff_check_digit(payload: str) -> str:
    c = 0
    for i, ch in enumerate(reversed(payload)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[(i + 1) % 8][ord(ch) - 48]]
    return str(_VERHOEFF_INV[c])


def iso7064_mod11_10_check(digits: str) -> int:
    """ISO 7064 MOD 11,10 check digit (German tax ID and VAT number)."""
    product = 10
    for ch in digits:
        s = (ord(ch) - 48 + product) % 10
        if s == 0:
            s = 10
        product = (2 * s) % 11
    check = 11 - product
    return 0 if check == 10 else check


# ---------------------------------------------------------------- cards and bank


def _card_issuer_ok(d: str) -> bool:
    n = len(d)
    p2, p3, p4 = int(d[:2]), int(d[:3]), int(d[:4])
    if d[0] == "4":
        return n in (13, 16, 19)
    if 51 <= p2 <= 55 or 2221 <= p4 <= 2720:
        return n == 16
    if p2 in (34, 37):
        return n == 15
    if p4 == 6011 or 644 <= p3 <= 649 or p2 == 65:
        return 16 <= n <= 19
    if p2 in (60, 81, 82) or p3 == 508:
        return n == 16
    if 300 <= p3 <= 305 or p2 in (36, 38, 39):
        return 14 <= n <= 19
    if 3528 <= p4 <= 3589:
        return 16 <= n <= 19
    if p2 == 62:
        return 16 <= n <= 19
    if p4 in (5018, 5020, 5038, 5893, 6304, 6759, 6761, 6762, 6763):
        return 12 <= n <= 19
    return False


def credit_card(digits: str) -> bool:
    if not 13 <= len(digits) <= 19 or not is_ascii_digits(digits) or all_same(digits):
        return False
    return luhn(digits) and _card_issuer_ok(digits)


IBAN_LENGTHS: dict[str, int] = {
    "AD": 24, "AE": 23, "AL": 28, "AT": 20, "AZ": 28, "BA": 20, "BE": 16, "BG": 22,
    "BH": 22, "BR": 29, "BY": 28, "CH": 21, "CR": 22, "CY": 28, "CZ": 24, "DE": 22,
    "DK": 18, "DO": 28, "EE": 20, "EG": 29, "ES": 24, "FI": 18, "FO": 18, "FR": 27,
    "GB": 22, "GE": 22, "GI": 23, "GL": 18, "GR": 27, "GT": 28, "HR": 21, "HU": 28,
    "IE": 22, "IL": 23, "IQ": 23, "IS": 26, "IT": 27, "JO": 30, "KW": 30, "KZ": 20,
    "LB": 28, "LC": 32, "LI": 21, "LT": 20, "LU": 20, "LV": 21, "MC": 27, "MD": 24,
    "ME": 22, "MK": 19, "MR": 27, "MT": 31, "MU": 30, "NL": 18, "NO": 15, "PK": 24,
    "PL": 28, "PS": 29, "PT": 25, "QA": 29, "RO": 24, "RS": 22, "SA": 24, "SC": 31,
    "SE": 24, "SI": 19, "SK": 24, "SM": 27, "ST": 25, "SV": 28, "TL": 23, "TN": 24,
    "TR": 26, "UA": 29, "VA": 22, "VG": 24, "XK": 20,
}  # fmt: skip


def _iban_mod97(s: str) -> int:
    rearranged = s[4:] + s[:4]
    return int("".join(str(int(ch, 36)) for ch in rearranged)) % 97


def iban(compact: str) -> bool:
    """``compact`` is the IBAN with spaces removed, upper case."""
    if len(compact) < 15 or not compact.isascii() or not compact.isalnum():
        return False
    expected = IBAN_LENGTHS.get(compact[:2])
    if expected is None or len(compact) != expected:
        return False
    if not (compact[2:4].isdigit() and compact[:2].isalpha()):
        return False
    return _iban_mod97(compact) == 1


def iban_check_digits(country: str, bban: str) -> str:
    rem = _iban_mod97(f"{country}00{bban}")
    return f"{98 - rem:02d}"


# ---------------------------------------------------------------- United States


def us_ssn(digits: str) -> bool:
    if len(digits) != 9 or not is_ascii_digits(digits):
        return False
    area, group, serial = int(digits[:3]), int(digits[3:5]), int(digits[5:])
    if area == 0 or area == 666 or area >= 900:
        return False
    return group != 0 and serial != 0


_ITIN_GROUPS = set(range(50, 66)) | set(range(70, 89)) | set(range(90, 93)) | set(range(94, 100))


def us_itin(digits: str) -> bool:
    if len(digits) != 9 or not is_ascii_digits(digits) or digits[0] != "9":
        return False
    return int(digits[3:5]) in _ITIN_GROUPS and digits[5:] != "0000"


_EIN_PREFIXES = {
    *range(1, 7), *range(10, 17), *range(20, 28), *range(30, 49), *range(50, 69),
    *range(71, 78), *range(80, 89), *range(90, 96), 98, 99,
}  # fmt: skip


def us_ein(digits: str) -> bool:
    if len(digits) != 9 or not is_ascii_digits(digits):
        return False
    return int(digits[:2]) in _EIN_PREFIXES


def aba_routing(digits: str) -> bool:
    if len(digits) != 9 or not is_ascii_digits(digits) or all_same(digits):
        return False
    prefix = int(digits[:2])
    if not (prefix <= 12 or 21 <= prefix <= 32 or 61 <= prefix <= 72 or prefix == 80):
        return False
    weights = (3, 7, 1, 3, 7, 1, 3, 7, 1)
    return sum(w * (ord(c) - 48) for w, c in zip(weights, digits, strict=True)) % 10 == 0


def aba_check_digit(first8: str) -> str:
    weights = (3, 7, 1, 3, 7, 1, 3, 7)
    total = sum(w * (ord(c) - 48) for w, c in zip(weights, first8, strict=True))
    return str((10 - total % 10) % 10)


def us_phone(digits: str) -> bool:
    """NANP: 10 digits (country code already stripped)."""
    if len(digits) != 10 or not is_ascii_digits(digits):
        return False
    area, exchange = digits[:3], digits[3:6]
    if area[0] in "01" or exchange[0] in "01":
        return False
    return area[1:] != "11" and exchange[1:] != "11" and area != "555"


# ---------------------------------------------------------------- India

_PAN_HOLDER = set("ABCFGHJLPT")


def in_pan(s: str) -> bool:
    return bool(re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", s)) and s[3] in _PAN_HOLDER


def in_aadhaar(digits: str) -> bool:
    return (
        len(digits) == 12
        and is_ascii_digits(digits)
        and digits[0] in "23456789"
        and not all_same(digits)
        and verhoeff(digits)
    )


UPI_HANDLES = frozenset(
    [
        "okaxis",
        "oksbi",
        "okhdfcbank",
        "okicici",
        "ybl",
        "ibl",
        "axl",
        "paytm",
        "upi",
        "apl",
        "fbl",
        "ikwik",
        "sbi",
        "hdfcbank",
        "icici",
        "axisbank",
        "pnb",
        "boi",
        "cnrb",
        "barodampay",
        "yesbank",
        "ybl",
        "ippb",
        "airtel",
        "jio",
        "freecharge",
        "waicici",
        "waaxis",
        "wahdfcbank",
        "wasbi",
        "rapl",
        "aubank",
        "idfcbank",
        "kotak",
        "indus",
        "federal",
        "dbs",
        "rbl",
        "bandhan",
        "yapl",
        "abfspay",
        "postbank",
        "allbank",
        "unionbank",
        "unionbankofindia",
        "cbin",
        "csbpay",
        "equitas",
        "jupiteraxis",
        "fam",
        "slice",
        "axisgo",
        "tapicici",
        "pingpay",
        "timecosmos",
        "okbizaxis",
    ]
)

IFSC_BANK_CODES = frozenset(
    [
        "SBIN",
        "HDFC",
        "ICIC",
        "UTIB",
        "PUNB",
        "BARB",
        "CNRB",
        "KKBK",
        "IDIB",
        "YESB",
        "INDB",
        "UBIN",
        "BKID",
        "CBIN",
        "IOBA",
        "UCBA",
        "MAHB",
        "FDRL",
        "KARB",
        "SIBL",
        "RATN",
        "PYTM",
        "AIRP",
        "IPOS",
        "SCBL",
        "HSBC",
        "CITI",
        "DBSS",
        "DCBL",
        "TMBL",
        "CSBK",
        "JAKA",
        "KVBL",
        "ORBC",
        "SYNB",
        "ALLA",
        "ANDB",
        "VIJB",
        "IBKL",
        "AUBL",
        "ESFB",
        "UJVN",
        "UTBI",
        "BDBL",
        "NSPB",
        "SRCB",
        "KCCB",
        "HVBK",
        "NKGS",
        "ABHY",
        "APMC",
        "COSB",
        "DLXB",
        "FINF",
        "JSFB",
        "SURY",
        "ESAF",
        "TNSC",
        "MSNU",
        "BACB",
    ]
)


def in_ifsc(s: str) -> bool:
    return bool(re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", s)) and s[:4] in IFSC_BANK_CODES


def in_ifsc_format(s: str) -> bool:
    return bool(re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", s))


_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        product = _GSTIN_CHARS.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return _GSTIN_CHARS[(36 - total % 36) % 36]


def in_gstin(s: str) -> bool:
    if not re.fullmatch(r"\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]", s):
        return False
    state = int(s[:2])
    if not (1 <= state <= 38 or state in (97, 99)):
        return False
    return in_pan(s[2:12]) and gstin_check_char(s[:14]) == s[14]


def in_phone(national10: str) -> bool:
    return len(national10) == 10 and is_ascii_digits(national10) and national10[0] in "6789"


# ---------------------------------------------------------------- EU


def de_tax_id(digits: str) -> bool:
    if len(digits) != 11 or not is_ascii_digits(digits) or digits[0] == "0":
        return False
    first10 = digits[:10]
    counts: dict[str, int] = {}
    for ch in first10:
        counts[ch] = counts.get(ch, 0) + 1
    repeated = [c for c, n in counts.items() if n > 1]
    if len(repeated) != 1 or counts[repeated[0]] > 3 or len(counts) not in (8, 9):
        return False
    if counts[repeated[0]] == 3 and repeated[0] * 3 in first10:
        return False
    return iso7064_mod11_10_check(first10) == int(digits[10])


def de_vat(digits: str) -> bool:
    return (
        len(digits) == 9
        and is_ascii_digits(digits)
        and digits[0] != "0"
        and iso7064_mod11_10_check(digits[:8]) == int(digits[8])
    )


def fr_vat_key(siren: str) -> str:
    return f"{(12 + 3 * (int(siren) % 97)) % 97:02d}"


def fr_vat(key_and_siren: str) -> bool:
    """11 characters: two-digit key plus the nine-digit SIREN."""
    if len(key_and_siren) != 11 or not is_ascii_digits(key_and_siren):
        return False
    siren = key_and_siren[2:]
    return luhn(siren) and fr_vat_key(siren) == key_and_siren[:2]


def fr_nir(digits: str) -> bool:
    """15 characters: 13 plus 2-digit key. Corsica departments 2A and 2B allowed."""
    if len(digits) != 15:
        return False
    body, key = digits[:13].upper(), digits[13:]
    if not key.isascii() or not key.isdigit():
        return False
    if body[5:7] in ("2A", "2B"):
        body = body[:5] + ("19" if body[5:7] == "2A" else "18") + body[7:]
    if not is_ascii_digits(body) or body[0] not in "12":
        return False
    month = int(body[3:5])
    if not (1 <= month <= 12 or 20 <= month <= 42 or 50 <= month <= 99):
        return False
    return 97 - int(body) % 97 == int(key)


def nl_bsn(digits: str) -> bool:
    if len(digits) != 9 or not is_ascii_digits(digits) or digits == "000000000":
        return False
    weights = (9, 8, 7, 6, 5, 4, 3, 2, -1)
    return sum(w * (ord(c) - 48) for w, c in zip(weights, digits, strict=True)) % 11 == 0


def pt_nif_check(first8: str) -> str:
    """Check digit of a Portuguese NIF: weights 9..2, mod 11, remainders 0 and 1 give 0."""
    total = sum(w * (ord(c) - 48) for w, c in zip(range(9, 1, -1), first8, strict=True))
    return str((11 - total) % 11 % 10)


def pt_nif(digits: str) -> bool:
    """Portuguese NIF/NIPC: 9 digits, first digit not 0, mod-11 check digit."""
    if len(digits) != 9 or not is_ascii_digits(digits) or digits[0] == "0":
        return False
    return pt_nif_check(digits[:8]) == digits[8]


def pl_pesel_check(first10: str) -> str:
    """Check digit of a PESEL: weights 1 3 7 9 repeating, (10 - sum mod 10) mod 10."""
    weights = (1, 3, 7, 9, 1, 3, 7, 9, 1, 3)
    total = sum(w * (ord(c) - 48) for w, c in zip(weights, first10, strict=True))
    return str((10 - total) % 10)


def pl_pesel(digits: str) -> bool:
    """Polish PESEL: 11 digits, YYMMDD with the century in the month, check digit."""
    if len(digits) != 11 or not is_ascii_digits(digits):
        return False
    century = int(digits[2:4]) // 20  # 0: 1900s, 1: 2000s, 2: 2100s, 3: 2200s, 4: 1800s
    year = (1900, 2000, 2100, 2200, 1800)[century] + int(digits[:2])
    month, day = int(digits[2:4]) % 20, int(digits[4:6])
    if not 1 <= month <= 12 or not 1 <= day <= _days_in_month(year, month):
        return False
    return pl_pesel_check(digits[:10]) == digits[10]


def _days_in_month(year: int, month: int) -> int:
    if month == 2:
        return 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28
    return 30 if month in (4, 6, 9, 11) else 31


_ES_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"


def es_dni_letter(number: int) -> str:
    return _ES_LETTERS[number % 23]


def es_dni(s: str) -> bool:
    return bool(re.fullmatch(r"\d{8}[A-Z]", s)) and es_dni_letter(int(s[:8])) == s[8]


def es_nie(s: str) -> bool:
    if not re.fullmatch(r"[XYZ]\d{7}[A-Z]", s):
        return False
    return es_dni_letter(int("XYZ".index(s[0]) * 10**7 + int(s[1:8]))) == s[8]


def es_cif(s: str) -> bool:
    """Company tax ID: letter, 7 digits, control digit or letter."""
    if not re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", s):
        return False
    d = s[1:8]
    even = sum(int(d[i]) for i in (1, 3, 5))
    odd = sum(sum(divmod(int(d[i]) * 2, 10)) for i in (0, 2, 4, 6))
    digit = (10 - (even + odd) % 10) % 10
    letter = "JABCDEFGHI"[digit]
    if s[0] in "PQRSNW":
        return s[8] == letter
    if s[0] in "ABEH":
        return s[8] == str(digit)
    return s[8] in (str(digit), letter)


def es_nif(s: str) -> bool:
    return es_dni(s) or es_nie(s) or es_cif(s)


def it_vat(digits: str) -> bool:
    if len(digits) != 11 or not is_ascii_digits(digits) or digits[:7] == "0000000":
        return False
    office = digits[7:10]  # province code of the issuing tax office
    if not ("001" <= office <= "100" or office in ("120", "121", "888", "999")):
        return False
    return luhn(digits)


_IT_ODD = (
    dict(zip("0123456789", (1, 0, 5, 7, 9, 13, 15, 17, 19, 21), strict=True))
    | dict(
        zip(
            "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
            (1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20, 11, 3, 6, 8, 12, 14, 16, 10, 22,
             25, 24, 23),
            strict=True,
        )
    )
)  # fmt: skip
_IT_EVEN = {c: i for i, c in enumerate("0123456789")} | {
    c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
}


def it_fiscal_check(first15: str) -> str:
    total = sum((_IT_ODD if i % 2 == 0 else _IT_EVEN)[c] for i, c in enumerate(first15))
    return chr(65 + total % 26)


_IT_OMOCODIA = {c: str(i) for i, c in enumerate("LMNPQRSTUV")}
_IT_DIGIT_POSITIONS = (6, 7, 9, 10, 12, 13, 14)


_IT_MONTH_LETTERS = "ABCDEHLMPRST"
_IT_DAYS_IN_MONTH = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def it_fiscal_code(s: str) -> bool:
    if len(s) != 16 or not s.isascii() or not s.isalnum() or s != s.upper():
        return False
    if it_fiscal_check(s[:15]) != s[15]:
        return False
    plain = list(s)
    for i in _IT_DIGIT_POSITIONS:  # omocodia replaces some digits with letters
        plain[i] = _IT_OMOCODIA.get(plain[i], plain[i])
    day_text = plain[9] + plain[10]
    if s[8] not in _IT_MONTH_LETTERS or not day_text.isdigit() or not (plain[6] + plain[7]).isdigit():
        return False
    day = int(day_text)
    if 41 <= day <= 71:  # +40 marks a woman
        day -= 40
    return 1 <= day <= _IT_DAYS_IN_MONTH[_IT_MONTH_LETTERS.index(s[8])]


def ie_ppsn_check(digits7: str, second: str = "") -> str:
    weights = (8, 7, 6, 5, 4, 3, 2)
    total = sum(w * (ord(c) - 48) for w, c in zip(weights, digits7, strict=True))
    if second:
        total += 9 * (0 if second == "W" else ord(second) - 64)
    return "WABCDEFGHIJKLMNOPQRSTUV"[total % 23]


def ie_ppsn(s: str) -> bool:
    m = re.fullmatch(r"(\d{7})([A-W])([A-IW]?)", s)
    if m is None:
        return False
    return ie_ppsn_check(m[1], m[3]) == m[2]


# Format-only VAT patterns for countries without a checksum implementation here.
EU_VAT_FORMATS: dict[str, str] = {
    "AT": r"U\d{8}",
    "BE": r"[01]\d{9}",
    "BG": r"\d{9,10}",
    "CY": r"\d{8}[A-Z]",
    "CZ": r"\d{8,10}",
    "DK": r"\d{8}",
    "EE": r"\d{9}",
    "EL": r"\d{9}",
    "FI": r"\d{8}",
    "HR": r"\d{11}",
    "HU": r"\d{8}",
    "LT": r"(?:\d{9}|\d{12})",
    "LU": r"\d{8}",
    "LV": r"\d{11}",
    "MT": r"\d{8}",
    "PL": r"\d{10}",
    "PT": r"\d{9}",
    "RO": r"\d{2,10}",
    "SE": r"\d{12}",
    "SI": r"\d{8}",
    "SK": r"\d{10}",
}


# ---------------------------------------------------------------- United Kingdom

_NINO_BAD_PREFIX = {"BG", "GB", "NK", "KN", "TN", "NT", "ZZ"}


def uk_nino(s: str) -> bool:
    if not re.fullmatch(r"[A-Z]{2}\d{6}[A-D]", s):
        return False
    return s[0] not in "DFIQUV" and s[1] not in "DFIQUVO" and s[:2] not in _NINO_BAD_PREFIX


def uk_nhs(digits: str) -> bool:
    if len(digits) != 10 or not is_ascii_digits(digits) or all_same(digits):
        return False
    total = sum((10 - i) * (ord(c) - 48) for i, c in enumerate(digits[:9]))
    check = 11 - total % 11
    if check == 11:
        check = 0
    return check != 10 and check == int(digits[9])
