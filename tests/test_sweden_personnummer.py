"""Tests for Sweden Personnummer detector."""
import pytest

from inkout.detectors import sweden_personnummer as detector


class TestSwedishPersonnummerDetector:
    """Test suite for Swedish Personnummer detection."""

    VALID_DATES = [
        "20000101",
        "19900515",
        "19851231",
        "20020615",
        "19750310",
    ]

    # Valid: 8-digit date + 4-digit serial + checksum (check digit)
    VALID_FULL = [
        "981231123401",  # 1998-12-31, serial 1234, check 01
        "750101123401",  # 1975-01-01, serial 1234, check 01
    ]
    # Actually let's use known-valid examples:
    # 860505123421 -> 1986-05-05, serial 1234, check 21
    VALID_FULL = [
        "860505123421",  # 1986-05-05, serial 1234, check digit 21
    ]

    def test_detects_valid_8_digit_personnummer(self):
        """Detect 8-digit date format without serial (legacy)."""
        # This represents just the date part
        found = detector.is_swedish_personnummer("20000101")
        assert found is True, "8-digit date-only format should be detected"

    def test_detects_valid_12_digit_personnummer(self):
        """Detect full 12-digit personnummer with check digit."""
        found = detector.is_swedish_personnummer("860505123421")
        assert found is True, "Valid 12-digit personnummer should be detected"

    def test_rejects_invalid_checksum(self):
        """Reject 12-digit strings with bad check digit."""
        # 860505123400 - check digit is 00 which is invalid for this serial
        found = detector.is_swedish_personnummer("860505123400")
        assert found is False, "Invalid checksum should be rejected"

    def test_rejects_too_short_input(self):
        """Reject strings shorter than 8 digits."""
        found = detector.is_swedish_personnummer("123456")
        assert found is False, "6-digit string should be rejected"

    def test_rejects_non_numeric(self):
        """Reject non-numeric input."""
        found = detector.is_swedish_personnummer("abcdefgh")
        assert found is False, "Non-numeric should be rejected"

    def test_rejects_invalid_date(self):
        """Reject impossible dates (month 13, day 32)."""
        found = detector.is_swedish_personnummer("991301123421")
        assert found is False, "Month 13 is invalid"

    def test_empty_string(self):
        """Empty string returns False."""
        found = detector.is_swedish_personnummer("")
        assert found is False

    def test_none_input(self):
        """None input returns False."""
        found = detector.is_swedish_personnummer(None)
        assert found is False

    def test_dash_separated_format(self):
        """Detect dash-separated: 991231-1234 (10 chars with dash)."""
        found = detector.is_swedish_personnummer("991231-1234")
        assert found is True, "Dash-separated format should be detected"
