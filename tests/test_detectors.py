from __future__ import annotations

import pytest

from inkout import Scrubber


def entities(s: Scrubber, text: str) -> list[str]:
    return [f.entity for f in s.find(text)]


def aadhaar() -> str:
    """One of UIDAI's published test UIDs (checksum-valid, not a person's number)."""
    return "999941057058"


# (text, expected entity). Each value carries its own checksum or context.
POSITIVE = [
    ("write to priya.sharma@example.co.in please", "EMAIL_ADDRESS"),
    ("card 4111 1111 1111 1111 expires 04/29", "CREDIT_CARD"),
    ("card 4111111111111111", "CREDIT_CARD"),
    ("amex 3782 822463 10005", "CREDIT_CARD"),
    ("IBAN DE89 3704 0044 0532 0130 00 thanks", "IBAN_CODE"),
    ("send to GB82WEST12345698765432 today", "IBAN_CODE"),
    ("call +49 151 23456789 now", "PHONE_NUMBER"),
    ("call +33 6 12 34 56 78 now", "PHONE_NUMBER"),
    ("server at 203.0.113.7 is down", "IP_ADDRESS"),
    ("from 2001:db8:85a3::8a2e:370:7334 only", "IP_ADDRESS"),
    ("key sk-proj-abcdefghijklmnopqrstuvwxyz0123456789ABCD leaked", "API_KEY"),
    ("aws AKIAIOSFODNN7EXAMPLE leaked", "API_KEY"),
    ("DOB: 14/03/1988", "DATE_OF_BIRTH"),
    ("born on 5 March 1990", "DATE_OF_BIRTH"),
    ("SSN 123-45-6789", "US_SSN"),
    ("my social security number is 123456789", "US_SSN"),
    ("ITIN 912-70-1234", "US_ITIN"),
    ("EIN 12-3456789", "US_EIN"),
    ("routing number 021000021", "US_ROUTING"),
    ("phone (415) 555-2671", "US_PHONE"),
    ("phone +1 415 555 2671", "US_PHONE"),
    ("Medicare 1EG4-TE5-MK73", "US_MBI"),
    (f"Aadhaar {aadhaar()[:4]} {aadhaar()[4:8]} {aadhaar()[8:]}", "IN_AADHAAR"),
    (f"my aadhaar is {aadhaar()}", "IN_AADHAAR"),
    ("Aadhaar XXXX XXXX 1234", "IN_AADHAAR_MASKED"),
    ("PAN ABCPE1234F", "IN_PAN"),
    ("pay priya.k@okaxis now", "IN_UPI_ID"),
    ("9876543210@ybl", "IN_UPI_ID"),
    ("IFSC SBIN0001234", "IN_IFSC"),
    ("A/c No: 123456789012 IFSC HDFC0001234", "IN_BANK_ACCOUNT"),
    ("mobile +91 98765 43210", "IN_PHONE"),
    ("98765 43210", "IN_PHONE"),
    ("GSTIN 27AAPFU0939F1ZV", "IN_GSTIN"),
    ("PIN code 380001", "IN_PIN_CODE"),
    ("voter id ABC1234567", "IN_VOTER_ID"),
    ("passport no K1234567", "IN_PASSPORT"),
    ("ABHA 91-1234-5678-9012", "IN_ABHA"),
    ("VAT DE136695976", "EU_VAT"),
    ("TVA FR40303265045", "EU_VAT"),
    ("Steuer-ID 65929970489", "DE_TAX_ID"),
    ("65 929 970 489", "DE_TAX_ID"),
    ("sécurité sociale 2 55 08 14 168 025 38", "FR_NIR"),
    ("BSN 111222333", "NL_BSN"),
    ("numer PESEL 44051401359", "PL_PESEL"),
    ("NIF 999999990", "PT_NIF"),
    ("contribuinte 501 964 843", "PT_NIF"),
    ("DNI 12345678Z", "ES_DNI"),
    ("NIE X1234567L", "ES_NIE"),
    ("codice fiscale RSSMRA85T10A562S", "IT_FISCAL_CODE"),
    ("PPS 1234567TW", "IE_PPSN"),
    ("NI number AB 12 34 56 C", "UK_NINO"),
    ("NHS number 943 476 5919", "UK_NHS"),
    ("tel 06 12 34 56 78", "PHONE_NUMBER"),
]


@pytest.mark.parametrize(("text", "entity"), POSITIVE)
def test_detects(scrubber: Scrubber, text: str, entity: str) -> None:
    assert entity in entities(scrubber, text), text


NEGATIVE = [
    "Order #48291037 shipped",
    "order no 123456789012 is delayed",
    "Invoice INV-2026-000123 is due",
    "created 2026-12-07T14:30:22Z by the nightly job",
    "ts 20261207143022 ok",
    "epoch 1765114222 stored",
    "request 3f0c9a52-8c1d-4b8e-9f3e-0a1b2c3d4e5f done",
    "upgrade to v2.13.4.1 now",
    "Tracking number 1Z999AA10123456784",
    "we served 4,213,889 requests",
    "meeting on 12/11/2025",
    "txn_ref: 9876543210",
    "SKU-98765-43210 is out of stock",
    "commit 3f786850e387550fdab836ed7e6dc881de23001b",
    "Pedido 4413794800434",
    "population 1400000000",
]


@pytest.mark.parametrize("text", NEGATIVE)
def test_hard_negatives_are_not_flagged(scrubber: Scrubber, text: str) -> None:
    assert entities(scrubber, text) == [], text


def test_bad_checksums_are_rejected(scrubber: Scrubber) -> None:
    assert not entities(scrubber, "card 4111 1111 1111 1112")
    assert not entities(scrubber, "IBAN DE89 3704 0044 0532 0130 01")
    assert not entities(scrubber, "GSTIN 27AAPFU0939F1ZA")
    assert not entities(scrubber, "SSN 000-45-6789")
    assert not entities(scrubber, "SSN 666-45-6789")
    assert not entities(scrubber, "PAN ABCXE1234F")


def test_format_only_matches_need_context(scrubber: Scrubber) -> None:
    assert not entities(scrubber, "value 380001 here")
    assert entities(scrubber, "pincode 380001") == ["IN_PIN_CODE"]
    assert not entities(scrubber, "values 123456789012 appear")
    # debug mode still shows the low-scoring candidate
    low = scrubber.find("value 380001 here", min_score=0.0, resolve=False)
    assert any(f.entity == "IN_PIN_CODE" and f.score < 0.5 for f in low)


def test_weak_checksums_need_context_when_bare(scrubber: Scrubber) -> None:
    assert not entities(scrubber, f"record {aadhaar()} processed")
    assert entities(scrubber, f"aadhaar {aadhaar()}") == ["IN_AADHAAR"]
    grouped = f"{aadhaar()[:4]} {aadhaar()[4:8]} {aadhaar()[8:]}"
    assert entities(scrubber, f"record {grouped} processed") == ["IN_AADHAAR"]


def test_context_on_another_line_does_not_count(scrubber: Scrubber) -> None:
    # the phone keyword on line one must not make the bare number on line two an Aadhaar
    assert entities(scrubber, f"mobile: 98765 43210\nrecord {aadhaar()}") == ["IN_PHONE"]


def test_regions_limit_national_detectors() -> None:
    only_us = Scrubber(regions=["US"])
    assert only_us.find("PAN ABCPE1234F") == []
    assert [f.entity for f in only_us.find("SSN 123-45-6789")] == ["US_SSN"]
    assert [f.entity for f in only_us.find("mail a@example.com")] == ["EMAIL_ADDRESS"]
    with pytest.raises(ValueError, match="unknown regions"):
        Scrubber(regions=["MARS"])


def test_profiles_narrow_entities() -> None:
    s = Scrubber(regions=["US", "IN"], profile="dpdp")
    assert "IN_PAN" in s.entities and "US_SSN" not in s.entities
    r = s.redact("PAN ABCPE1234F, SSN 123-45-6789")
    assert r.report.profile == "dpdp"
    assert r.report.categories == {"Government identifier": 1}
    hipaa = Scrubber(regions=["US"], profile="hipaa").redact("SSN 123-45-6789 mail a@example.com")
    assert hipaa.report.categories == {"Social Security numbers": 1, "Email addresses": 1}
    gdpr = Scrubber(regions=["EU"], profile="gdpr").redact("BSN 111222333")
    assert "National identification number (Art. 87)" in gdpr.report.categories
    with pytest.raises(ValueError, match="unknown profile"):
        Scrubber(profile="ccpa")


def test_include_and_exclude() -> None:
    s = Scrubber(regions=["US"], entities=["US_SSN"])
    assert s.entities == ["US_SSN"]
    s = Scrubber(regions=["US"], exclude=["EMAIL_ADDRESS"])
    assert s.find("a@example.com") == []


def test_allow_and_deny_lists() -> None:
    s = Scrubber(allow=["support@example.com"], deny=["Project Falcon"])
    r = s.redact("write support@example.com about project falcon or a@example.com")
    assert "support@example.com" in r.text
    assert "<CUSTOM_1>" in r.text and "<EMAIL_ADDRESS_1>" in r.text


def test_normalisation_catches_obfuscated_digits() -> None:
    s = Scrubber(regions=["IN"])
    devanagari = "फोन +९१ ९८७६५ ४३२१०"
    assert [f.entity for f in s.find(devanagari)] == ["IN_PHONE"]
    fullwidth = "mobile ＋91　98765　43210"
    assert [f.entity for f in s.find(fullwidth)] == ["IN_PHONE"]
    zero_width = "card 4111​ 1111 1111 1111"
    assert [f.entity for f in Scrubber().find(zero_width)] == ["CREDIT_CARD"]
    # offsets point into the original string
    f = s.find(devanagari)[0]
    assert devanagari[f.start : f.end] == "+९१ ९८७६५ ४३२१०"


def test_overlap_longest_span_wins() -> None:
    s = Scrubber(regions=["IN"])
    found = s.find("pay 9876543210@okaxis today")
    assert [f.entity for f in found] == ["IN_UPI_ID"]


def test_spans_cover_original_text(scrubber: Scrubber) -> None:
    text = "Mail a.b@example.com and SSN 123-45-6789."
    for f in scrubber.find(text):
        assert text[f.start : f.end] == f.text


def test_hash_mask_drop_operators() -> None:
    text = "SSN 123-45-6789 and 4111 1111 1111 1111"
    s = Scrubber(operators={"US_SSN": "mask", "CREDIT_CARD": "hash"})
    out = s.redact(text).text
    assert "***-**-6789" in out and "<CREDIT_CARD#" in out
    assert s.redact(text).text == out  # hashing is stable within a scrubber
    assert Scrubber(operators={"*": "drop"}).redact("a@example.com hi").text == " hi"
    with pytest.raises(ValueError, match="operator"):
        Scrubber(operators={"US_SSN": "shred"})


def test_one_way_mask_for_logs(scrubber: Scrubber) -> None:
    assert scrubber.mask("SSN 123-45-6789") == "SSN ***-**-6789"
    out = scrubber.mask("card 4111 1111 1111 1111")
    assert out == "card **** **** **** 1111"


def test_entity_priority_when_regions_overlap() -> None:
    # a bare 10-digit number starting 9 is a valid Indian mobile and a valid NANP number
    text = "mobile 9876543210"
    assert [f.entity for f in Scrubber(regions=["IN", "US"]).find(text)] == ["IN_PHONE"]
    assert [f.entity for f in Scrubber(regions=["US", "IN"]).find(text)] == ["US_PHONE"]


def test_email_with_accented_domain():
    found = Scrubber().find("Écrire à karin.blom@expéditeur.fr ou jörg@bücher.de.")
    assert [f.text for f in found] == ["karin.blom@expéditeur.fr", "jörg@bücher.de"]


def test_ipv6_followed_by_colon_or_dot():
    text = "IP address d3d3:e5e6:8b0b:c013:71f0:530c:f313:993d: seen."
    assert [f.text for f in Scrubber().find(text)] == ["d3d3:e5e6:8b0b:c013:71f0:530c:f313:993d"]
    assert Scrubber().find("log 10:30:45: started") == []


def test_dutch_and_german_compound_phone_keywords():
    found = Scrubber(regions=["EU"]).find("Telefoonnummer: 06-23456789 en Telefonnummer: 030 1234567")
    assert [f.text for f in found] == ["06-23456789", "030 1234567"]
