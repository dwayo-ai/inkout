from __future__ import annotations

import pytest

from inkout import Scrubber
from inkout.detectors.se import SwedishPersonnummerDetector


def test_swedish_personnummer_detector():
    """Test Swedish Personnummer detector"""
    detector = SwedishPersonnummerDetector()
    
    # Valid personnummer
    valid_personnummers = [
        "19801231-1234",
        "19950518-9876", 
        "20000101-0001",
        "19801231+1234"  # Also valid with + separator
    ]
    
    for pn in valid_personnummers:
        assert detector.validate(pn), f"Should validate {pn}"
        assert detector.normalize(pn) == pn, f"Should normalize {pn}"
    
    # Invalid personnummer
    invalid_personnummers = [
        "19801231-1235",  # Wrong checksum
        "19950518-9877",  # Wrong checksum
        "20000101-0002",  # Wrong checksum
        "19801331-1234",  # Invalid month (13)
        "19801232-1234",  # Invalid day (32)
        "19801231-123",   # Too short
        "19801231-12345", # Too long
        "abc12345-6789",  # Invalid format
    ]
    
    for pn in invalid_personnummers:
        assert not detector.validate(pn), f"Should not validate {pn}"


def test_luhn_algorithm():
    """Test Luhn algorithm implementation"""
    detector = SwedishPersonnummerDetector()
    
    # Valid checksums
    valid_numbers = [
        "19801231-1234",  # Valid
        "19950518-9876",  # Valid
    ]
    
    for num in valid_numbers:
        assert detector._luhn_check(num.replace('-', '')), f"Should pass Luhn check for {num}"
    
    # Invalid checksums
    invalid_numbers = [
        "19801231-1235",  # Invalid checksum
        "19950518-9877",  # Invalid checksum
    ]
    
    for num in invalid_numbers:
        assert not detector._luun_check(num.replace('-', '')), f"Should fail Luhn check for {num}"


def test_detection_in_text():
    """Test detection in larger text"""
    detector = SwedishPersonnummerDetector()
    
    text = """
    My Swedish ID is 19801231-1234 and my friend's is 19950518-9876.
    We both live in Stockholm. Invalid: 19801231-1235 (wrong checksum).
    """
    
    results = detector.detect(text)
    assert len(results) == 2, f"Should detect 2 personnummer, found {len(results)}"
    
    # Check first detection
    first = results[0]
    assert first['type'] == 'swedish_personnummer'
    assert first['value'] == '19801231-1234'
    assert first['confidence'] == 0.95
    assert first['normalized'] == '19801231-1234'
    
    # Check second detection
    second = results[1]
    assert second['type'] == 'swedish_personnummer'
    assert second['value'] == '19950518-9876'
    assert second['confidence'] == 0.95
    assert second['normalized'] == '19950518-9876'


def test_integration_with_scrubber():
    """Test integration with main Scrubber class"""
    scrubber = Scrubber()
    
    # Should have the detector
    assert 'swedish_personnummer' in scrubber.detectors
    
    # Test detection
    text = "My Swedish ID: 19801231-1234"
    entities = scrubber.find(text)
    
    # Find the personnummer entity
    personnummer_entities = [e for e in entities if e.entity == 'swedish_personnummer']
    assert len(personnummer_entities) == 1
    
    entity = personnummer_entities[0]
    assert entity.value == '19801231-1234'
    assert entity.confidence == 0.95