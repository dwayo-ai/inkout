"""Swedish Personnummer Detector

This module implements a detector for Swedish Personnummer (personal identity numbers).
Personnummer are 10-digit numbers in the format YYYYMMDD-XXXX, where:
- YYYYMMDD is the date of birth
- XXXX is a sequential number with a check digit

The last digit is a Luhn checksum digit.

Examples:
- 19801231-1234
- 19950518-9876
"""

from .base import BaseDetector
import re


class SwedishPersonnummerDetector(BaseDetector):
    """Detector for Swedish Personnummer"""
    
    def __init__(self):
        super().__init__()
        self.name = "swedish_personnummer"
        self.description = "Detects Swedish Personnummer (Personal Identity Numbers)"
        self.regex_pattern = re.compile(
            r'\b(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])[-+]?\d{4}\b'
        )
        
    def validate(self, value: str) -> bool:
        """Validate a Swedish Personnummer using Luhn algorithm"""
        # Remove any separators
        cleaned = value.replace('-', '').replace('+', '')
        
        # Check basic format
        if not self.regex_pattern.fullmatch(cleaned):
            return False
            
        # Check length
        if len(cleaned) != 10:
            return False
            
        # Validate using Luhn algorithm
        return self._luhn_check(cleaned)
    
    def _luhn_check(self, number: str) -> bool:
        """Check if a number passes the Luhn algorithm"""
        # Convert to list of integers
        digits = [int(d) for d in number]
        
        # Double every second digit from right to left
        for i in range(len(digits) - 2, -1, -2):
            doubled = digits[i] * 2
            if doubled > 9:
                doubled = doubled - 9
            digits[i] = doubled
            
        # Sum all digits
        total = sum(digits)
        
        # Check if divisible by 10
        return total % 10 == 0
    
    def normalize(self, value: str) -> str:
        """Normalize a Swedish Personnummer to standard format YYYYMMDD-XXXX"""
        # Remove any separators
        cleaned = value.replace('-', '').replace('+', '')
        
        if not self.validate(cleaned):
            return value
            
        # Format with hyphen
        return f"{cleaned[:4]}-{cleaned[4:]}"
    
    def detect(self, text: str) -> list:
        """Detect all Swedish Personnummer in text"""
        matches = self.regex_pattern.findall(text)
        results = []
        
        for match in matches:
            # Reconstruct the full number
            full_number = f"{match[0]}{match[1]}{match[2]}-{match[3]}"
            
            if self.validate(full_number):
                results.append({
                    'type': 'swedish_personnummer',
                    'value': full_number,
                    'start': text.find(full_number),
                    'end': text.find(full_number) + len(full_number),
                    'confidence': 0.95,
                    'normalized': self.normalize(full_number)
                })
                
        return results