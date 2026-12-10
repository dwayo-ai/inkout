"""EU member state and UK detectors."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, Optional

from inkout.detectors.base import RegexDetector


class SwedenPersonnummerDetector(RegexDetector):
    """Swedish Personnummer (personal identity number) detector.

    Swedish personnummer have the following format:
    - YYYYMMDD-XXXX or YYYYMMDD+XXXX
    - The last four digits include a check digit
    - The separator can be either '-' (for people under 100) or '+' (for people 100+)
    - Valid years: 1900-2099
    """

    def __init__(self) -> None:
        # Regex to match Swedish personnummer
        # Supports: YYYYMMDD-XXXX and YYYYMMDD+XXXX
        # Where YYYY is birth year, MM is birth month, DD is birth day
        # XXXX includes a check digit calculated using modulo 10
        pattern = r"\b(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[-+]?\d{4}\b"
        super().__init__(
            name="sweden_personnummer",
            display_name="Sweden Personnummer",
            description="Swedish personal identity number",
            pattern=pattern,
            context="sweden_personnummer",
        )

    def validate(self, text: str, match: re.Match[str]) -> bool:
        """Validate a Swedish personnummer using checksum algorithm."""
        full_match = match.group(0)
        
        # Remove the separator
        clean_number = full_match.replace("-", "").replace("+", "")
        
        # Extract components
        year = int(clean_number[0:4])
        month = int(clean_number[4:6])
        day = int(clean_number[6:8])
        digits = clean_number[8:12]
        
        # Basic date validation
        try:
            # For years < 2000, assume 1900s
            # For years >= 2000, assume 2000s
            if year < 2000:
                full_year = 1900 + year % 100
            else:
                full_year = 2000 + year % 100
                
            datetime.strptime(f"{full_year}-{month:02d}-{day:02d}", "%Y-%m-%d")
        except ValueError:
            return False
        
        # Checksum validation (Luhn algorithm)
        total = 0
        for i, char in enumerate(digits):
            digit = int(char)
            if i % 2 == 0:
                # Double every second digit
                doubled = digit * 2
                if doubled > 9:
                    doubled = doubled - 9
                total += doubled
            else:
                total += digit
        
        # Valid if checksum is 0
        return total % 10 == 0


class SwedenCorporateIdDetector(RegexDetector):
    """Swedish Corporate ID (organisationsnummer) detector.

    Swedish corporate IDs have the format:
    - XXXXXX-XXXX or XXXXXX-XXXXX
    - 6 digits followed by a dash and 4-5 digits
    - Includes a check digit
    """

    def __init__(self) -> None:
        # Regex to match Swedish corporate ID
        pattern = r"\b\d{6}-\d{4,5}\b"
        super().__init__(
            name="sweden_corporate_id",
            display_name="Sweden Corporate ID",
            description="Swedish corporate identity number",
            pattern=pattern,
            context="sweden_corporate_id",
        )

    def validate(self, text: str, match: re.Match[str]) -> bool:
        """Validate a Swedish corporate ID using checksum algorithm."""
        full_match = match.group(0)
        
        # Remove the separator
        clean_number = full_match.replace("-", "")
        
        # Must be exactly 10 digits
        if len(clean_number) != 10:
            return False
        
        # Checksum validation (weighted sum)
        weights = [2, 1, 2, 1, 2, 1, 2, 1, 2]
        total = 0
        
        for i in range(9):
            digit = int(clean_number[i])
            total += digit * weights[i]
        
        remainder = total % 10
        check_digit = 10 - remainder if remainder != 0 else 0
        
        return check_digit == int(clean_number[9])


class SwedenIdCardDetector(RegexDetector):
    """Swedish ID Card (personbevis) number detector.

    Swedish ID card numbers have various formats but typically:
    - 12 digits (YYYYMMDDXXXX)
    - Or 10 digits (YYMMDD-XXXX)
    """

    def __init__(self) -> None:
        # Regex to match Swedish ID card numbers
        pattern = r"\b(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{4}\b|\b\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[-+]?\d{4}\b"
        super().__init__(
            name="sweden_id_card",
            display_name="Sweden ID Card",
            description="Swedish ID card number",
            pattern=pattern,
            context="sweden_id_card",
        )

    def validate(self, text: str, match: re.Match[str]) -> bool:
        """Validate a Swedish ID card number."""
        full_match = match.group(0)
        
        # Normalize the number
        clean_number = full_match.replace("-", "").replace("+", "")
        
        # Basic length check
        if len(clean_number) not in [10, 12]:
            return False
        
        # For 12-digit format, validate date
        if len(clean_number) == 12:
            year = int(clean_number[0:4])
            month = int(clean_number[4:6])
            day = int(clean_number[6:8])
            
            try:
                datetime.strptime(f"{year}-{month:02d}-{day:02d}", "%Y-%m-%d")
            except ValueError:
                return False
        
        # For 10-digit format, validate date
        elif len(clean_number) == 10:
            year = int(clean_number[0:2])
            month = int(clean_number[2:4])
            day = int(clean_number[4:6])
            
            # Assume 1900s for years < 100
            full_year = 1900 + year
            try:
                datetime.strptime(f"{full_year}-{month:02d}-{day:02d}", "%Y-%m-%d")
            except ValueError:
                return False
        
        return True


# Registry of Swedish detectors
SWEDEN_DETECTORS = [
    SwedenPersonnummerDetector(),
    SwedenCorporateIdDetector(),
    SwedenIdCardDetector(),
]