"""Synthetic values with valid checksums, one generator per entity.

Nothing here comes from a real person: every value is random, built to pass the public
checksum of its format. Each generator returns a surface string, written the way people
actually write it (spaces, hyphens, contiguous).
"""

from __future__ import annotations

import random
import string
from collections.abc import Callable

from inkout import validators as v

Gen = Callable[[random.Random], str]

_LETTERS = string.ascii_uppercase
_FIRST = ["Priya", "Rahul", "Anita", "Vikram", "Meera", "Arjun", "Sofia", "Lukas", "Emma", "Mateo",
          "Chiara", "Pieter", "Aoife", "James", "Olivia", "Noah", "Hannah", "Jean", "Lucia", "Ravi"]  # fmt: skip
_LAST = ["Sharma", "Patel", "Iyer", "Nair", "Mehta", "Rossi", "Müller", "Dubois", "García", "Jansen",
         "Murphy", "Smith", "Johnson", "Brown", "Kapoor", "Singh", "Fischer", "Martin", "Silva", "Byrne"]  # fmt: skip
_DOMAINS = ["example.com", "mail.example.org", "corp.example.net", "example.co.in", "example.de",
            "example.fr", "example.co.uk"]  # fmt: skip


def digits(rng: random.Random, n: int) -> str:
    return "".join(rng.choice("0123456789") for _ in range(n))


def letters(rng: random.Random, n: int) -> str:
    return "".join(rng.choice(_LETTERS) for _ in range(n))


def group(s: str, sizes: tuple[int, ...], sep: str) -> str:
    out, i = [], 0
    for size in sizes:
        out.append(s[i : i + size])
        i += size
    return sep.join(out)


def person_name(rng: random.Random) -> str:
    return f"{rng.choice(_FIRST)} {rng.choice(_LAST)}"


# ---------------------------------------------------------------- global


def email(rng: random.Random) -> str:
    first, last = rng.choice(_FIRST).lower(), rng.choice(_LAST).lower()
    first = "".join(c for c in first if c.isascii())
    last = "".join(c for c in last if c.isascii())
    local = rng.choice(
        [f"{first}.{last}", f"{first}{rng.randint(1, 99)}", f"{first[0]}{last}", f"{last}_{first}"]
    )
    return f"{local}@{rng.choice(_DOMAINS)}"


def credit_card(rng: random.Random) -> str:
    kind = rng.choice(["visa", "visa", "mc", "mc2", "amex", "rupay", "discover", "diners"])
    if kind == "visa":
        body, size = "4" + digits(rng, 14), 16
    elif kind == "mc":
        body, size = str(rng.randint(51, 55)) + digits(rng, 13), 16
    elif kind == "mc2":
        body, size = str(rng.randint(2221, 2720)) + digits(rng, 11), 16
    elif kind == "amex":
        body, size = rng.choice(["34", "37"]) + digits(rng, 12), 15
    elif kind == "rupay":
        body, size = rng.choice(["60", "81", "82"]) + digits(rng, 13), 16
    elif kind == "discover":
        body, size = "6011" + digits(rng, 11), 16
    else:
        body, size = rng.choice(["36", "38"]) + digits(rng, 11), 14
    number = body + v.luhn_check_digit(body)
    assert len(number) == size
    if size == 15:
        return rng.choice([number, group(number, (4, 6, 5), " ")])
    if size == 14:
        return rng.choice([number, group(number, (4, 6, 4), " ")])
    return rng.choice([number, group(number, (4, 4, 4, 4), " "), group(number, (4, 4, 4, 4), "-")])


_IBAN_COUNTRIES = ["DE", "GB", "FR", "NL", "ES", "IT", "IE", "BE", "AT"]


def iban(rng: random.Random) -> str:
    cc = rng.choice(_IBAN_COUNTRIES)
    size = v.IBAN_LENGTHS[cc] - 4
    if cc in ("GB", "NL", "IE"):
        bban = letters(rng, 4) + digits(rng, size - 4)
    elif cc == "IT":
        bban = rng.choice(_LETTERS) + digits(rng, size - 1)
    else:
        bban = digits(rng, size)
    compact = cc + v.iban_check_digits(cc, bban) + bban
    return rng.choice(
        [
            compact,
            group(
                compact,
                tuple([4] * (len(compact) // 4)) + ((len(compact) % 4,) if len(compact) % 4 else ()),
                " ",
            ),
        ]
    )


_EU_CALLING = {
    "49": (10, 11), "33": (9, 9), "31": (9, 9), "34": (9, 9), "39": (10, 10), "353": (9, 9),
}  # fmt: skip


def eu_phone(rng: random.Random) -> str:
    cc = rng.choice(list(_EU_CALLING))
    low, high = _EU_CALLING[cc]
    national = str(rng.randint(1, 9)) + digits(rng, rng.randint(low, high) - 1)
    return rng.choice(
        [
            f"+{cc} {national}",
            f"+{cc} {national[:3]} {national[3:]}",
            f"+{cc}{national}",
            f"+{cc} {national[:2]} {national[2:5]} {national[5:]}",
        ]
    )


def ipv4(rng: random.Random) -> str:
    while True:
        parts = [rng.randint(1, 223), rng.randint(0, 255), rng.randint(0, 255), rng.randint(1, 254)]
        if parts[0] not in (10, 127, 169, 172, 192):
            return ".".join(map(str, parts))


def api_key(rng: random.Random) -> str:
    kind = rng.choice(["aws", "gh", "sk", "slack"])
    alnum = string.ascii_letters + string.digits
    if kind == "aws":
        return "AKIA" + "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(16))
    if kind == "gh":
        return "ghp_" + "".join(rng.choice(alnum) for _ in range(36))
    if kind == "sk":
        return "sk-" + "".join(rng.choice(alnum) for _ in range(40))
    return "xoxb-" + digits(rng, 11) + "-" + "".join(rng.choice(alnum) for _ in range(24))


def date_of_birth(rng: random.Random) -> str:
    y, m, d = rng.randint(1950, 2005), rng.randint(1, 12), rng.randint(1, 28)
    mon = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1]
    return rng.choice([f"{d:02d}/{m:02d}/{y}", f"{y}-{m:02d}-{d:02d}", f"{d} {mon} {y}", f"{mon} {d}, {y}"])


# ---------------------------------------------------------------- United States


def us_ssn(rng: random.Random) -> str:
    area = rng.choice([x for x in range(1, 900) if x != 666])
    s = f"{area:03d}{rng.randint(1, 99):02d}{rng.randint(1, 9999):04d}"
    return rng.choice([group(s, (3, 2, 4), "-"), group(s, (3, 2, 4), "-"), group(s, (3, 2, 4), " "), s])


def us_itin(rng: random.Random) -> str:
    grp = rng.choice(sorted(v._ITIN_GROUPS))
    s = f"9{digits(rng, 2)}{grp:02d}{rng.randint(1, 9999):04d}"
    return rng.choice([group(s, (3, 2, 4), "-"), s])


def us_ein(rng: random.Random) -> str:
    prefix = rng.choice(sorted(v._EIN_PREFIXES))
    return f"{prefix:02d}-{digits(rng, 7)}"


def us_routing(rng: random.Random) -> str:
    prefix = rng.choice([*range(0, 13), *range(21, 33), *range(61, 73), 80])
    first8 = f"{prefix:02d}{digits(rng, 6)}"
    return first8 + v.aba_check_digit(first8)


def us_phone(rng: random.Random) -> str:
    area = f"{rng.randint(2, 9)}{rng.randint(0, 9)}{rng.randint(0, 9)}"
    while area[1:] == "11" or area == "555":
        area = f"{rng.randint(2, 9)}{rng.randint(0, 9)}{rng.randint(0, 9)}"
    exchange = f"{rng.randint(2, 9)}{rng.randint(0, 9)}{rng.randint(0, 9)}"
    while exchange[1:] == "11":
        exchange = f"{rng.randint(2, 9)}{rng.randint(0, 9)}{rng.randint(0, 9)}"
    line = digits(rng, 4)
    return rng.choice(
        [
            f"({area}) {exchange}-{line}",
            f"{area}-{exchange}-{line}",
            f"+1 {area} {exchange} {line}",
            f"+1-{area}-{exchange}-{line}",
            f"{area}.{exchange}.{line}",
        ]
    )


_MBI_LETTERS = "ACDEFGHJKMNPQRTUVWXY"


def us_mbi(rng: random.Random) -> str:
    def letter() -> str:
        return rng.choice(_MBI_LETTERS)

    def alnum() -> str:
        return rng.choice(_MBI_LETTERS + "0123456789")

    s = (
        str(rng.randint(1, 9)) + letter() + alnum() + digits(rng, 1)
        + letter() + alnum() + digits(rng, 1) + letter() + letter() + digits(rng, 2)
    )  # fmt: skip
    return rng.choice([s, f"{s[:4]}-{s[4:7]}-{s[7:]}"])


# ---------------------------------------------------------------- India


def in_aadhaar(rng: random.Random) -> str:
    body = rng.choice("23456789") + digits(rng, 10)
    s = body + v.verhoeff_check_digit(body)
    return rng.choice([group(s, (4, 4, 4), " "), group(s, (4, 4, 4), " "), group(s, (4, 4, 4), "-"), s])


def in_aadhaar_masked(rng: random.Random) -> str:
    return rng.choice(["XXXX XXXX ", "xxxx-xxxx-", "**** **** ", "XXXXXXXX"]) + digits(rng, 4)


def in_pan(rng: random.Random) -> str:
    return (
        letters(rng, 3)
        + rng.choice("ABCFGHJLPT")
        + rng.choice(_LETTERS)
        + digits(rng, 4)
        + rng.choice(_LETTERS)
    )


def in_upi(rng: random.Random) -> str:
    handle = rng.choice(["okaxis", "oksbi", "okhdfcbank", "okicici", "ybl", "ibl", "paytm", "apl", "axl"])
    local = rng.choice(
        [
            digits(rng, 10),
            f"{rng.choice(_FIRST).lower()}{rng.randint(1, 99)}",
            f"{rng.choice(_FIRST).lower()}.{rng.choice(_LAST).lower()}",
        ]
    )
    local = "".join(c for c in local if c.isascii())
    return f"{local}@{handle}"


def in_ifsc(rng: random.Random) -> str:
    bank = rng.choice(["SBIN", "HDFC", "ICIC", "UTIB", "PUNB", "BARB", "KKBK", "YESB", "IDIB", "CNRB"])
    return bank + "0" + "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(6))


def in_bank_account(rng: random.Random) -> str:
    return rng.choice("123456789") + digits(rng, rng.randint(9, 15))


def in_phone(rng: random.Random) -> str:
    n = rng.choice("6789") + digits(rng, 9)
    return rng.choice([f"+91 {n[:5]} {n[5:]}", f"+91{n}", f"{n[:5]} {n[5:]}", n, f"+91-{n}", f"0{n}"])


def in_gstin(rng: random.Random) -> str:
    state = rng.randint(1, 37)
    first14 = f"{state:02d}{in_pan(rng)}{rng.choice('123456789ABCDEFGH')}Z"
    return first14 + v.gstin_check_char(first14)


def in_pin(rng: random.Random) -> str:
    return str(rng.randint(1, 9)) + digits(rng, 5)


def in_voter(rng: random.Random) -> str:
    return letters(rng, 3) + digits(rng, 7)


def in_passport(rng: random.Random) -> str:
    return rng.choice("ABCDEFGHJKLMNOPRSTUVWY") + str(rng.randint(1, 9)) + digits(rng, 6)


def in_abha(rng: random.Random) -> str:
    s = digits(rng, 14)
    return rng.choice([group(s, (2, 4, 4, 4), "-"), s])


# ---------------------------------------------------------------- EU


def de_tax_id(rng: random.Random) -> str:
    while True:
        first10 = str(rng.randint(1, 9)) + digits(rng, 9)
        s = first10 + str(v.iso7064_mod11_10_check(first10))
        if v.de_tax_id(s):
            return rng.choice([s, f"{s[:2]} {s[2:5]} {s[5:8]} {s[8:]}"])


def fr_nir(rng: random.Random) -> str:
    dept = rng.choice([f"{rng.randint(1, 95):02d}", "2A", "2B"])
    body = f"{rng.choice('12')}{digits(rng, 2)}{rng.randint(1, 12):02d}{dept}{digits(rng, 6)}"
    numeric = body.replace("2A", "19").replace("2B", "18") if body[5:7] in ("2A", "2B") else body
    s = body + f"{97 - int(numeric) % 97:02d}"
    return rng.choice([s, f"{s[0]} {s[1:3]} {s[3:5]} {s[5:7]} {s[7:10]} {s[10:13]} {s[13:]}"])


def nl_bsn(rng: random.Random) -> str:
    weights = (9, 8, 7, 6, 5, 4, 3, 2)
    while True:
        first8 = digits(rng, 8)
        last = sum(w * int(c) for w, c in zip(weights, first8, strict=True)) % 11
        if last <= 9 and v.nl_bsn(first8 + str(last)):
            s = first8 + str(last)
            return rng.choice([s, f"{s[:3]} {s[3:6]} {s[6:]}"])


def pt_nif(rng: random.Random) -> str:
    first8 = str(rng.choice((1, 2, 3, 5, 6, 8, 9))) + digits(rng, 7)
    s = first8 + v.pt_nif_check(first8)
    return rng.choice([s, f"{s[:3]} {s[3:6]} {s[6:]}"])


def pl_pesel(rng: random.Random) -> str:
    while True:
        year = rng.randint(1900, 2099)
        month = rng.randint(1, 12) + (20 if year >= 2000 else 0)
        s9 = f"{year % 100:02d}{month:02d}{rng.randint(1, 28):02d}{digits(rng, 3)}"
        s = s9 + digits(rng, 1)
        s = s + v.pl_pesel_check(s)
        if v.pl_pesel(s):
            return s


def es_dni(rng: random.Random) -> str:
    n = rng.randint(10_000_000, 99_999_999)
    return f"{n}{v.es_dni_letter(n)}"


def es_nie(rng: random.Random) -> str:
    x = rng.choice("XYZ")
    rest = rng.randint(0, 9_999_999)
    return f"{x}{rest:07d}{v.es_dni_letter('XYZ'.index(x) * 10**7 + rest)}"


def it_fiscal_code(rng: random.Random) -> str:
    consonants = "BCDFGHJKLMNPQRSTVWXZ"
    first15 = (
        "".join(rng.choice(consonants) for _ in range(6)) + digits(rng, 2)
        + rng.choice("ABCDEHLMPRST") + f"{rng.choice([rng.randint(1, 28), rng.randint(41, 68)]):02d}"
        + rng.choice(_LETTERS) + digits(rng, 3)
    )  # fmt: skip
    return first15 + v.it_fiscal_check(first15)


def ie_ppsn(rng: random.Random) -> str:
    d = digits(rng, 7)
    second = rng.choice(["", "", "A", "W"])
    return d + v.ie_ppsn_check(d, second) + second


def eu_vat(rng: random.Random) -> str:
    cc = rng.choice(["DE", "FR", "NL", "ES", "IT", "IE"])
    if cc == "DE":
        first8 = str(rng.randint(1, 9)) + digits(rng, 7)
        body = first8 + str(v.iso7064_mod11_10_check(first8))
    elif cc == "FR":
        while True:
            siren = digits(rng, 8)
            siren += v.luhn_check_digit(siren)
            if siren[0] != "0":
                break
        body = v.fr_vat_key(siren) + siren
    elif cc == "NL":
        body = nl_bsn(rng).replace(" ", "") + "B" + f"{rng.randint(1, 99):02d}"
    elif cc == "ES":
        digits7 = digits(rng, 7)
        even = sum(int(digits7[i]) for i in (1, 3, 5))
        odd = sum(sum(divmod(int(digits7[i]) * 2, 10)) for i in (0, 2, 4, 6))
        control = (10 - (even + odd) % 10) % 10
        body = f"{rng.choice('ABEH')}{digits7}{control}"
    elif cc == "IT":
        while True:
            first10 = digits(rng, 7) + f"{rng.randint(1, 100):03d}"
            body = first10 + v.luhn_check_digit(first10)
            if v.it_vat(body):
                break
    else:
        d = digits(rng, 7)
        body = d + v.ie_ppsn_check(d)
    s = cc + body
    return rng.choice([s, s, f"{cc} {body}"])


def uk_nino(rng: random.Random) -> str:
    first = rng.choice("ABCEGHJKLMNOPRSTWXYZ")
    second = rng.choice("ABCEGHJKLMNPRSTWXYZ")
    if first + second in {"BG", "GB", "NK", "KN", "TN", "NT", "ZZ"}:
        return uk_nino(rng)
    s = f"{first}{second}{digits(rng, 6)}{rng.choice('ABCD')}"
    return rng.choice([s, f"{s[:2]} {s[2:4]} {s[4:6]} {s[6:8]} {s[8]}"])


def uk_nhs(rng: random.Random) -> str:
    while True:
        first9 = digits(rng, 9)
        total = sum((10 - i) * int(c) for i, c in enumerate(first9))
        check = 11 - total % 11
        check = 0 if check == 11 else check
        if check != 10:
            s = first9 + str(check)
            return rng.choice([group(s, (3, 3, 4), " "), s])


GENERATORS: dict[str, Gen] = {
    "EMAIL_ADDRESS": email,
    "CREDIT_CARD": credit_card,
    "IBAN_CODE": iban,
    "PHONE_NUMBER": eu_phone,
    "IP_ADDRESS": ipv4,
    "API_KEY": api_key,
    "DATE_OF_BIRTH": date_of_birth,
    "US_SSN": us_ssn,
    "US_ITIN": us_itin,
    "US_EIN": us_ein,
    "US_ROUTING": us_routing,
    "US_PHONE": us_phone,
    "US_MBI": us_mbi,
    "IN_AADHAAR": in_aadhaar,
    "IN_AADHAAR_MASKED": in_aadhaar_masked,
    "IN_PAN": in_pan,
    "IN_UPI_ID": in_upi,
    "IN_IFSC": in_ifsc,
    "IN_BANK_ACCOUNT": in_bank_account,
    "IN_PHONE": in_phone,
    "IN_GSTIN": in_gstin,
    "IN_PIN_CODE": in_pin,
    "IN_VOTER_ID": in_voter,
    "IN_PASSPORT": in_passport,
    "IN_ABHA": in_abha,
    "EU_VAT": eu_vat,
    "DE_TAX_ID": de_tax_id,
    "FR_NIR": fr_nir,
    "NL_BSN": nl_bsn,
    "PL_PESEL": pl_pesel,
    "PT_NIF": pt_nif,
    "ES_DNI": es_dni,
    "ES_NIE": es_nie,
    "IT_FISCAL_CODE": it_fiscal_code,
    "IE_PPSN": ie_ppsn,
    "UK_NINO": uk_nino,
    "UK_NHS": uk_nhs,
}
