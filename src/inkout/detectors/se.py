"""Detector for Swedish Personnummer (personnummer)."""

from __future__ import annotations

import re
from collections.abc import Iterator

from inkout import validators as v
from inkout.detectors.base import Detector, L, Match, R, RegexDetector, Verdict

# Swedish Personnummer format: YYMMDD-XXXX or YYMMDD+XXXX
# Where:
# - YYMMDD: Date of birth
# - XXXX: Serial number (4 digits)
# - The check digit is calculated using the Modulus 10 algorithm
# - The separator is either '-' or '+'

# Regular expression for Swedish Personnummer
# Captures: year, month, day, serial, and separator
SE_PERSONNUMMER_REGEX = (
    r"^(?P<year>[0-9]{2})(?P<month>[0-9]{2})(?P<day>[0-9]{2})"
    r"(?P<sep>[-+])(?P<serial>[0-9]{4})$")

# Check digit calculation: Modulus 10 algorithm
# Weighting: 2,1,2,1,2,1,2,1,2,1,2,1
# Multiply each digit by its weight, sum them, then take modulo 10
# If result is 0, check digit is 0, else subtract from 10

# Precompute weights for efficiency
WEIGHTS = [2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1]


class SE_PersonnummerDetector(RegexDetector):
    """Detector for Swedish Personnummer (personnummer)."""

    def __init__(self) -> None:
        super().__init__(SE_PERSONNUMMER_REGEX)

    def validate(self, match: Match) -> Verdict:
        """Validate the Swedish Personnummer using Modulus 10 algorithm."""
        # Extract components
        year = int(match.group("year"))
        month = int(match.group("month"))
        day = int(match.group("day"))
        serial = match.group("serial")
        sep = match.group("sep")

        # Validate date of birth
        if not (1 <= month <= 12):
            return Verdict.INVALID
        if not (1 <= day <= 31):
            return Verdict.INVALID

        # Validate day based on month
        days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        if month == 2 and year % 4 == 0 and (year % 100 != 0 or year % 400 == 0):
            days_in_month[1] = 29  # Leap year
        if day > days_in_month[month - 1]:
            return Verdict.INVALID

        # Validate serial number
        if len(serial) != 4 or not serial.isdigit():
            return Verdict.INVALID

        # Validate separator
        if sep not in ['-', '+']:
            return Verdict.INVALID

        # Calculate check digit
        # Combine all digits except the last one (the check digit itself)
        digits = match.group("year") + match.group("month") + match.group("day") + serial
        total = 0
        for i, digit_char in enumerate(digits):
            digit = int(digit_char)
            total += digit * WEIGHTS[i]

        check_digit = (10 - (total % 10)) % 10

        # The last digit of the serial should be the check digit
        if int(serial[-1]) != check_digit:
            return Verdict.INVALID

        return Verdict.VALID

# Register the detector
SE_DETECTORS = [SE_PersonnummerDetector()]