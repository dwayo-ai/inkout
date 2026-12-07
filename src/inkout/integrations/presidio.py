"""Export inkout findings in Presidio's shape, so existing Presidio anonymizer code can
consume them. ``to_presidio_dicts`` needs nothing extra; ``to_presidio`` returns real
``RecognizerResult`` objects and needs ``pip install 'inkout[presidio]'``."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from inkout.types import Finding

# inkout entity names that differ from Presidio's
_NAMES = {
    "EMAIL_ADDRESS": "EMAIL_ADDRESS",
    "CREDIT_CARD": "CREDIT_CARD",
    "IBAN_CODE": "IBAN_CODE",
    "PHONE_NUMBER": "PHONE_NUMBER",
    "IP_ADDRESS": "IP_ADDRESS",
    "PERSON": "PERSON",
    "ADDRESS": "LOCATION",
    "DATE_OF_BIRTH": "DATE_TIME",
    "US_SSN": "US_SSN",
    "US_ITIN": "US_ITIN",
    "US_PASSPORT": "US_PASSPORT",
    "US_PHONE": "PHONE_NUMBER",
    "IN_PHONE": "PHONE_NUMBER",
    "IN_PAN": "IN_PAN",
    "IN_AADHAAR": "IN_AADHAAR",
    "IN_VOTER_ID": "IN_VOTER",
    "IN_PASSPORT": "IN_PASSPORT",
    "UK_NHS": "UK_NHS",
    "UK_NINO": "UK_NINO",
    "IT_FISCAL_CODE": "IT_FISCAL_CODE",
    "ES_NIE": "ES_NIE",
}


def presidio_entity(entity: str) -> str:
    """Presidio's name for an inkout entity, or the inkout name when Presidio has none."""
    return _NAMES.get(entity, entity)


def to_presidio_dicts(findings: Iterable[Finding]) -> list[dict[str, Any]]:
    return [
        {
            "entity_type": presidio_entity(f.entity),
            "start": f.start,
            "end": f.end,
            "score": f.score,
            "recognition_metadata": {"recognizer_name": f.detector},
        }
        for f in findings
    ]


def to_presidio(findings: Iterable[Finding]) -> list[Any]:
    try:
        from presidio_analyzer import RecognizerResult
    except ImportError as exc:
        raise ImportError("needs the 'presidio' extra: pip install 'inkout[presidio]'") from exc
    return [
        RecognizerResult(
            entity_type=presidio_entity(f.entity),
            start=f.start,
            end=f.end,
            score=f.score,
            recognition_metadata={"recognizer_name": f.detector},
        )
        for f in findings
    ]
