"""Test cases for Swedish Personnummer detector."""

import pytest

from inkout import Scrubber
from inkout.detectors.se import SE_PersonnummerDetector


def test_valid_personnummer():
    """Test valid Swedish Personnummer."""
    detector = SE_PersonnummerDetector()
    scrubber = Scrubber(detectors=[detector])

    # Valid example: 850412-1234
    text = "My SSN is 850412-1234."
    matches = list(scrubber.find(text))
    assert len(matches) == 1
    assert matches[0].entity == "850412-1234"
    assert matches[0].verdict == "valid"

    # Valid example with '+' separator: 850412+1234
    text = "My SSN is 850412+1234."
    matches = list(scrubber.find(text))
    assert len(matches) == 1
    assert matches[0].entity == "850412+1234"
    assert matches[0].verdict == "valid"


def test_invalid_date():
    """Test invalid date in Personnummer."""
    detector = SE_PersonnummerDetector()
    scrubber = Scrubber(detectors=[detector])

    # Invalid month
    text = "Invalid: 851312-1234."
    matches = list(scrubber.find(text))
    assert len(matches) == 0

    # Invalid day
    text = "Invalid: 850431-1234."
    matches = list(scrubber.find(text))
    assert len(matches) == 0


def test_invalid_serial():
    """Test invalid serial number."""
    detector = SE_PersonnummerDetector()
    scrubber = Scrubber(detectors=[detector])

    # Serial too short
    text = "Invalid: 850412-123."
    matches = list(scrubber.find(text))
    assert len(matches) == 0

    # Serial has non-digit
    text = "Invalid: 850412-12a3."
    matches = list(scrubber.find(text))
    assert len(matches) == 0


def test_invalid_separator():
    """Test invalid separator."""
    detector = SE_PersonnummerDetector()
    scrubber = Scrubber(detectors=[detector])

    # Invalid separator
    text = "Invalid: 850412*1234."
    matches = list(scrubber.find(text))
    assert len(matches) == 0


def test_invalid_check_digit():
    """Test invalid check digit."""
    detector = SE_PersonnummerDetector()
    scrubber = Scrubber(detectors=[detector])

    # Wrong check digit
    text = "Invalid: 850412-1235."
    matches = list(scrubber.find(text))
    assert len(matches) == 0


def test_leap_year():
    """Test leap year handling."""
    detector = SE_PersonnummerDetector()
    scrubber = Scrubber(detectors=[detector])

    # Valid leap year: 2000
    text = "Valid leap year: 000229-1234."
    matches = list(scrubber.find(text))
    assert len(matches) == 1
    assert matches[0].entity == "000229-1234"
    assert matches[0].verdict == "valid"

    # Invalid leap year: 1900
    text = "Invalid leap year: 000229-1234."
    matches = list(scrubber.find(text))
    assert len(matches) == 0


def test_edge_cases():
    """Test edge cases."""
    detector = SE_PersonnummerDetector()
    scrubber = Scrubber(detectors=[detector])

    # Empty string
    text = ""
    matches = list(scrubber.find(text))
    assert len(matches) == 0

    # No match
    text = "No personnummer here."
    matches = list(scrubber.find(text))
    assert len(matches) == 0