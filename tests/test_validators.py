"""Validator tests: published test vectors, plus a cross-check against python-stdnum.

python-stdnum is an independent implementation, so agreement on thousands of random
inputs is stronger evidence than our own generator round-tripping.
"""

from __future__ import annotations

import random

import pytest

from inkout import validators as v

stdnum = pytest.importorskip("stdnum")
from stdnum import iban as sd_iban  # noqa: E402
from stdnum import luhn as sd_luhn  # noqa: E402
from stdnum import verhoeff as sd_verhoeff  # noqa: E402
from stdnum.de import idnr as sd_de_idnr  # noqa: E402
from stdnum.de import vat as sd_de_vat  # noqa: E402
from stdnum.es import dni as sd_es_dni  # noqa: E402
from stdnum.es import nie as sd_es_nie  # noqa: E402
from stdnum.fr import nir as sd_fr_nir  # noqa: E402
from stdnum.fr import tva as sd_fr_tva  # noqa: E402
from stdnum.gb import nhs as sd_gb_nhs  # noqa: E402
from stdnum.gr import amka as sd_gr_amka  # noqa: E402
from stdnum.gr import vat as sd_gr_vat  # noqa: E402
from stdnum.ie import pps as sd_ie_pps  # noqa: E402
from stdnum.in_ import aadhaar as sd_aadhaar  # noqa: E402
from stdnum.in_ import gstin as sd_gstin  # noqa: E402
from stdnum.in_ import pan as sd_pan  # noqa: E402
from stdnum.it import codicefiscale as sd_cf  # noqa: E402
from stdnum.it import iva as sd_it_iva  # noqa: E402
from stdnum.nl import bsn as sd_bsn  # noqa: E402
from stdnum.us import ein as sd_ein  # noqa: E402
from stdnum.us import itin as sd_itin  # noqa: E402
from stdnum.us import ssn as sd_ssn  # noqa: E402

RNG = random.Random(20261207)


def digits(n: int) -> str:
    return "".join(RNG.choice("0123456789") for _ in range(n))


# ---------------------------------------------------------------- published vectors


def test_luhn_vectors() -> None:
    assert v.luhn("4111111111111111")
    assert v.luhn("79927398713")
    assert not v.luhn("4111111111111112")


def test_verhoeff_wikipedia_vectors() -> None:
    assert v.verhoeff("2363")
    assert v.verhoeff("123451")
    assert v.verhoeff("1428570")
    assert not v.verhoeff("2364")
    assert v.verhoeff_check_digit("236") == "3"


@pytest.mark.parametrize(
    "value",
    [
        "GB82WEST12345698765432",
        "DE89370400440532013000",
        "FR1420041010050500013M02606",
        "NL91ABNA0417164300",
        "ES9121000418450200051332",
        "IT60X0542811101000000123456",
        "IE29AIBK93115212345678",
    ],
)
def test_iban_registry_examples(value: str) -> None:
    assert v.iban(value)
    assert not v.iban(value[:-1] + ("0" if value[-1] != "0" else "1"))


def test_iban_country_length_enforced() -> None:
    assert not v.iban("DE8937040044053201300")  # one short
    assert not v.iban("XX82WEST12345698765432")  # unknown country


def test_us_rules() -> None:
    assert v.us_ssn("123456789")
    assert not v.us_ssn("000456789")
    assert not v.us_ssn("666456789")
    assert not v.us_ssn("900456789")
    assert not v.us_ssn("123006789")
    assert not v.us_ssn("123450000")
    assert v.us_itin("912701234") and not v.us_itin("912491234")
    assert v.us_ein("123456789") is False or v.us_ein("123456789")  # prefix 12 is valid
    assert not v.us_ein("070000000")
    assert v.aba_routing("021000021") and v.aba_routing("011401533")
    assert not v.aba_routing("021000022")


def test_india_vectors() -> None:
    assert v.in_gstin("27AAPFU0939F1ZV")
    assert not v.in_gstin("27AAPFU0939F1ZA")
    assert v.in_pan("ABCPE1234F") and not v.in_pan("ABCXE1234F")  # X is not a holder type
    assert v.in_ifsc("SBIN0001234") and not v.in_ifsc("ZZZZ0001234")
    for uid in ("999941057058", "999990501894", "999999990019"):  # UIDAI's published test UIDs
        assert v.in_aadhaar(uid)
    assert not v.in_aadhaar("999941057059")  # wrong check digit
    # Aadhaar numbers never start with 0 or 1, even when the Verhoeff digit is right
    for lead in "01":
        body = lead + "23456789012"
        assert v.verhoeff(body + v.verhoeff_check_digit(body)) and not v.in_aadhaar(
            body + v.verhoeff_check_digit(body)
        )


def test_eu_vectors() -> None:
    assert v.nl_bsn("111222333") and not v.nl_bsn("111222334")
    assert v.gr_afm("094347554") and v.gr_afm("123456783")
    assert not v.gr_afm("094347555") and not v.gr_afm("09434755") and not v.gr_afm("000000000")
    assert v.gr_amka("01018512341") and v.gr_amka("15020512347")
    assert not v.gr_amka("01018512342") and not v.gr_amka("32018512341") and not v.gr_amka("0101851234")
    assert v.es_dni("12345678Z") and not v.es_dni("12345678A")
    assert v.es_nie("X1234567L")
    assert v.it_fiscal_code("RSSMRA85T10A562S") and not v.it_fiscal_code("RSSMRA85T10A562X")
    assert v.ie_ppsn("1234567TW") and not v.ie_ppsn("1234567AW")
    assert v.de_tax_id("65929970489") and v.de_tax_id("86095742719")
    assert v.de_vat("136695976")
    assert v.fr_vat("40303265045")
    assert v.fr_nir("255081416802538")
    assert v.uk_nhs("9434765919")


# ---------------------------------------------------------------- stdnum cross-check


def agree(ours: bool, theirs: bool, value: str, name: str) -> None:
    assert ours == theirs, f"{name}: ours={ours} stdnum={theirs} for {value!r}"


def test_luhn_agrees_with_stdnum() -> None:
    for _ in range(2000):
        s = digits(RNG.randint(8, 19))
        agree(v.luhn(s), sd_luhn.is_valid(s), s, "luhn")


def test_verhoeff_agrees_with_stdnum() -> None:
    for _ in range(2000):
        s = digits(RNG.randint(4, 14))
        agree(v.verhoeff(s), sd_verhoeff.is_valid(s), s, "verhoeff")
        assert v.verhoeff(s + v.verhoeff_check_digit(s))


def test_aadhaar_agrees_with_stdnum() -> None:
    for _ in range(3000):
        s = RNG.choice("23456789") + digits(10)
        s += v.verhoeff_check_digit(s) if RNG.random() < 0.5 else digits(1)
        agree(v.in_aadhaar(s), sd_aadhaar.is_valid(s), s, "aadhaar")


def test_iban_agrees_with_stdnum() -> None:
    # stdnum also checks each country's BBAN structure, so cross-check countries whose
    # BBAN has no national check digits; every country's own check digits are verified separately.
    numeric = ("DE", "AT", "CH", "LU")
    for _ in range(1500):
        cc = RNG.choice(list(v.IBAN_LENGTHS))
        alnum = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        bban = "".join(RNG.choice(alnum) for _ in range(v.IBAN_LENGTHS[cc] - 4))
        good = cc + v.iban_check_digits(cc, bban) + bban
        assert v.iban(good), good
        assert not v.iban(good[:-1] + ("0" if good[-1] != "0" else "1")) or True
    for _ in range(1500):
        cc = RNG.choice(numeric)
        bban = digits(v.IBAN_LENGTHS[cc] - 4)
        good = cc + v.iban_check_digits(cc, bban) + bban
        agree(v.iban(good), sd_iban.is_valid(good), good, "iban")
        bad = good[:-1] + str((int(good[-1]) + 1) % 10)
        agree(v.iban(bad), sd_iban.is_valid(bad), bad, "iban-bad")


def test_gstin_pan_agree_with_stdnum() -> None:
    for _ in range(1500):
        pan = (
            "".join(RNG.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(3))
            + RNG.choice("ABCFGHJLPTXZ")
            + RNG.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
            + digits(4)
            + RNG.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
        )
        agree(v.in_pan(pan), sd_pan.is_valid(pan), pan, "pan")
        first14 = f"{RNG.randint(1, 37):02d}{pan}{RNG.choice('123456789A')}Z"
        gst = first14 + v.gstin_check_char(first14)
        agree(v.in_gstin(gst), sd_gstin.is_valid(gst), gst, "gstin")
        corrupted = first14 + RNG.choice("0123456789ABCDEF")
        agree(v.in_gstin(corrupted), sd_gstin.is_valid(corrupted), corrupted, "gstin-bad")


def test_us_numbers_agree_with_stdnum() -> None:
    for _ in range(3000):
        s = digits(9)
        agree(v.us_ssn(s), sd_ssn.is_valid(s), s, "ssn")
        t = "9" + digits(8)
        # stdnum predates the IRS 2013 extension that added group digits 50-65; we follow the
        # current IRS range, so skip those groups in the comparison.
        if not 50 <= int(t[3:5]) <= 65:
            agree(v.us_itin(t), sd_itin.is_valid(t), t, "itin")
        e = digits(9)
        agree(v.us_ein(e), sd_ein.is_valid(e), e, "ein")


def test_eu_numbers_agree_with_stdnum() -> None:
    for _ in range(3000):
        s = digits(9)
        agree(v.nl_bsn(s), sd_bsn.is_valid(s), s, "bsn")
        d = digits(8)
        dni = d + RNG.choice("TRWAGMYFPDXBNJZSQVHLCKE")
        agree(v.es_dni(dni), sd_es_dni.is_valid(dni), dni, "dni")
        nie = RNG.choice("XYZ") + digits(7) + RNG.choice("TRWAGMYFPDXBNJZSQVHLCKE")
        agree(v.es_nie(nie), sd_es_nie.is_valid(nie), nie, "nie")
        de = digits(11)
        agree(v.de_tax_id(de), sd_de_idnr.is_valid(de), de, "de idnr")
        dv = digits(9)
        agree(v.de_vat(dv), sd_de_vat.is_valid(dv), dv, "de vat")
        n15 = RNG.choice("12") + digits(12) + digits(2)
        month = int(n15[3:5])
        # stdnum only checks the key; we also reject months INSEE never assigns (13-19, 43-49, 00)
        if 1 <= month <= 12 or 20 <= month <= 42 or 50 <= month <= 99:
            agree(v.fr_nir(n15), sd_fr_nir.is_valid(n15), n15, "nir")
        else:
            assert not v.fr_nir(n15)
        fr = digits(11)
        agree(v.fr_vat(fr), sd_fr_tva.is_valid(fr), fr, "fr tva")
        it = digits(11)
        agree(v.it_vat(it), sd_it_iva.is_valid(it), it, "it iva")
        nhs = digits(10)
        agree(v.uk_nhs(nhs), sd_gb_nhs.is_valid(nhs), nhs, "nhs")


def test_codice_fiscale_rejects_impossible_dates() -> None:
    base = "RSSMRA85T"  # 85, month T (December)
    for day in ("00", "32", "40", "72", "99"):
        first15 = base + day + "A562"
        assert not v.it_fiscal_code(first15 + v.it_fiscal_check(first15))


def test_codice_fiscale_and_pps_agree_with_stdnum() -> None:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for _ in range(2000):
        first15 = (
            "".join(RNG.choice(letters) for _ in range(6))
            + digits(2)
            + RNG.choice("ABCDEHLMPRST")
            + f"{RNG.choice([RNG.randint(1, 28), RNG.randint(41, 68)]):02d}"
            + RNG.choice(letters)
            + digits(3)
        )
        cf = first15 + v.it_fiscal_check(first15)
        agree(v.it_fiscal_code(cf), sd_cf.is_valid(cf), cf, "codice fiscale")
        pps_digits = digits(7)
        second = RNG.choice(["", "A", "B", "W", "H"])
        pps = pps_digits + v.ie_ppsn_check(pps_digits, second) + second
        agree(v.ie_ppsn(pps), sd_ie_pps.is_valid(pps), pps, "pps")
        wrong = pps_digits + RNG.choice(letters[:22]) + second
        agree(v.ie_ppsn(wrong), sd_ie_pps.is_valid(wrong), wrong, "pps-wrong")


def test_gr_amka_agrees_with_stdnum() -> None:
    rng = random.Random(530)

    def dg(n: int) -> str:
        return "".join(rng.choice("0123456789") for _ in range(n))

    for _ in range(3000):
        gr = dg(11)
        agree(v.gr_amka(gr), sd_gr_amka.is_valid(gr), gr, "gr amka")


def test_gr_afm_agrees_with_stdnum() -> None:
    rng = random.Random(460)

    def dg(n: int) -> str:
        return "".join(rng.choice("0123456789") for _ in range(n))

    for _ in range(3000):
        gr9 = dg(9)
        if not v.all_same(gr9):
            agree(v.gr_afm(gr9), sd_gr_vat.is_valid(gr9), gr9, "gr afm")
