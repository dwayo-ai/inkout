"""Sweden Personnummer detector.

Detects Swedish personal identity numbers (Personnummer) and
organization numbers (Organisationsnummer).

Format:
  - Personnummer: YYYYMMDD-XXXX or YYYYMMDDXXXX (10-11 digits)
  - Organisationsnummer: YYYYMMDD-XXX or YYYYMMDDXXX (10-11 digits)

Validation uses the Luhn algorithm on the last 10 digits.
"""
import re
from typing import Dict, List, Optional, Union

from .base import BaseDetector


class SwedenPersonnummerDetector(BaseDetector):
    """Detects Swedish personal identity numbers and organization numbers."""
    
    def __init__(self):
        super().__init__()
        self.name = "sweden_personnummer"
        self.description = "Swedish Personnummer and Organisationsnummer detector"
        
    def validate_luhn(self, number_str: str) -> bool:
        """Validate using Luhn algorithm."""
        # Remove any hyphens and take last 10 digits
        clean = re.sub(r'[^0-9]', '', number_str)
        if len(clean) < 10:
            return False
            
        digits = list(map(int, clean[-10:]))
        
        # Luhn algorithm
        sum_ = 0
        for i, digit in enumerate(digits):
            if i % 2 == 0:  # Even position (0-based)
                doubled = digit * 2
                sum_ += doubled if doubled < 10 else doubled - 9
            else:  # Odd position
                sum_ += digit
                
        return sum_ % 10 == 0
    
    def validate_date(self, year: int, month: int, day: int) -> bool:
        """Validate date components."""
        if not (1 <= month <= 12):
            return False
        if not (1 <= day <= 31):
            return False
            
        # Basic year validation
        if year < 1900 or year > 2099:
            return False
            
        return True
    
    def detect(self, text: str) -> List[Dict[str, Union[str, int, bool]]]:
        """Detect Swedish personnummer and organisation numbers in text."""
        patterns = [
            # YYYYMMDD-XXXX (10 digits + hyphen)
            r'\b(\d{4})(\d{2})(\d{2})[-]?(\d{4})\b',
            # YYYYMMDD-XXX (9 digits + hyphen, organisationsnummer)
            r'\b(\d{4})(\d{2})(\d{2})[-]?(\d{3})\b',
        ]
        
        results = []
        
        for pattern in patterns:
            matches = re.finditer(pattern, text)
            
            for match in matches:
                full_match = match.group(0)
                year = int(match.group(1))
                month = int(match.group(2))
                day = int(match.group(3))
                
                # Determine if it's personnummer or organisationsnummer
                if len(match.group(4)) == 4:
                    # Personnummer
                    type_ = "personnummer"
                    is_valid = self.validate_luhn(full_match) and self.validate_date(year, month, day)
                else:
                    # Organisationsnummer
                    type_ = "organisationsnummer"
                    is_valid = self.validate_luhn(full_match)
                
                results.append({
                    "detector": self.name,
                    "type": type_,
                    "value": full_match,
                    "start": match.start(),
                    "end": match.end(),
                    "is_valid": is_valid,
                    "confidence": 0.9 if is_valid else 0.7,
                    "context": {
                        "year": year,
                        "month": month,
                        "day": day,
                        "check_digit": match.group(4)
                    }
                })
        
        return results
    
    def get_supported_types(self) -> List[str]:
        """Return supported data types."""
        return ["personnummer", "organisationsnummer"]