"""Validators checked against rules read from the issuing authority's own published pages.

Each block names its source and the date it was read. Rules we could not read from an
official page are not here; docs/verification.md lists them.
"""

from __future__ import annotations

import itertools
import string

from inkout import validators as v

# https://www.irs.gov/businesses/small-businesses-self-employed/how-eins-are-assigned-and-valid-ein-prefixes
# (IRS, page reviewed 2026-11-04, read 2026-12-08): the table of valid EIN prefixes.
IRS_EIN_PREFIXES = {
    *range(1, 7), *range(10, 17), *range(20, 28), *range(30, 49), *range(50, 69),
    *range(71, 78), *range(80, 89), *range(90, 96), 98, 99,
}  # fmt: skip


def test_ein_prefixes_match_irs_table():
    assert {p for p in range(100) if v.us_ein(f"{p:02d}1234567")} == IRS_EIN_PREFIXES
    assert len(IRS_EIN_PREFIXES) == 83


# https://www.gov.uk/hmrc-internal-manuals/national-insurance-manual/nim39110 (HMRC NIM39110,
# updated 2026-11-12, read 2026-12-08): two letters, six digits, suffix A-D; D, F, I, Q, U, V are
# not used in either of the first two positions; O is not used in the second; the prefixes BG,
# GB, KN, NK, NT, TN and ZZ are not to be used.
def test_nino_prefixes_match_hmrc_rules():
    barred = set("DFIQUV")
    reserved = {"BG", "GB", "KN", "NK", "NT", "TN", "ZZ"}
    for a, b in itertools.product(string.ascii_uppercase, repeat=2):
        allowed = a not in barred and b not in barred and b != "O" and a + b not in reserved
        assert v.uk_nino(f"{a}{b}123456A") is allowed, a + b


def test_nino_suffix_is_a_to_d():
    assert [v.uk_nino("AB123456" + s) for s in "ABCDE"] == [True, True, True, True, False]


# https://secure.ssa.gov/poms.nsf/lnx/0110201035 (SSA POMS RM 10201.035, effective 2011-06-23,
# read 2026-12-08): an SSN is invalid if the area is 000, 666 or in the 900 series, the group is
# 00, or the serial is 0000.
def test_ssn_invalid_values_match_ssa():
    for area in range(1000):
        assert v.us_ssn(f"{area:03d}121234") is (area not in {0, 666} and area < 900)
    assert not v.us_ssn("123001234")
    assert not v.us_ssn("123450000")
    assert v.us_ssn("123451234")
