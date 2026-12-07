"""Hard negatives: things that look like IDs but are not.

Order and invoice numbers, timestamps, UUIDs and version strings must not be flagged as
phone numbers, accounts or cards. A candidate is dropped when it overlaps one of these
spans or directly follows a word like "order no", unless the entity's own context
keywords are nearby.
"""

from __future__ import annotations

import re

_SPAN_PATTERNS = (
    # ISO date and date-time, with or without separators
    re.compile(
        r"(?<![A-Za-z0-9])(?:19|20)\d{2}-?(?:0[1-9]|1[0-2])-?(?:0[1-9]|[12]\d|3[01])"
        r"(?:[T ]?(?:[01]\d|2[0-3]):?[0-5]\d(?::?[0-5]\d)?(?:\.\d{1,9})?(?:Z|[+-]\d{2}:?\d{2})?)?"
        r"(?![A-Za-z0-9])"
    ),
    # 14-digit compact timestamp: yyyymmddhhmmss
    re.compile(
        r"(?<![A-Za-z0-9])(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])"
        r"(?:[01]\d|2[0-3])[0-5]\d[0-5]\d(?![A-Za-z0-9])"
    ),
    # dd/mm/yyyy and dd-mm-yyyy
    re.compile(
        r"(?<![A-Za-z0-9])(?:0?[1-9]|[12]\d|3[01])[-/.](?:0?[1-9]|1[0-2])[-/.](?:19|20)\d{2}"
        r"(?![A-Za-z0-9])"
    ),
    # epoch seconds and milliseconds
    re.compile(r"(?<![A-Za-z0-9])1[4-9]\d{8}(?:\d{3})?(?![A-Za-z0-9])"),
    # UUID
    re.compile(
        r"(?<![A-Za-z0-9])[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{12}(?![A-Za-z0-9])"
    ),
    # dotted version after "v" or "version"
    re.compile(r"(?<![A-Za-z0-9])(?:v|ver\.?|version)[ ]?\d+(?:\.\d+){2,3}(?![A-Za-z0-9])", re.IGNORECASE),
)

_PREFIX_WORDS = (
    "order|invoice|inv|tracking|awb|ticket|ref|reference|txn|transaction|shipment|booking|"
    "receipt|case|sku|serial|batch|job|build|pnr|utr|rrn|lot|request|consignment|parcel|"
    "reservation|confirmation|claim|policy|voucher|coupon|token|session|"
    "pedido|factura|bestellung|rechnung|commande|facture|bestelling|factuur|ordine|fattura|"
    "numero de pedido|n° de commande"
)
_PREFIX = re.compile(
    rf"(?<![A-Za-z])(?:{_PREFIX_WORDS})(?![A-Za-z])"
    r"(?:[ _]?(?:no\.?|number|num|id|ref|reference|code|#))?[\"']?[ ]{0,2}[:#=\-]?[ ]{0,2}[\"']?$",
    re.IGNORECASE,
)


def negative_spans(text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for pattern in _SPAN_PATTERNS:
        spans.extend(m.span() for m in pattern.finditer(text))
    return spans


def overlaps_negative(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    """True if the candidate sits on a timestamp, UUID, version string and so on. A candidate
    that strictly contains one (a UPI ID that starts with digits) is not that thing."""
    for s, e in spans:
        if start < e and s < end:
            if start <= s and e <= end and (start, end) != (s, e):
                continue
            return True
    return False


def follows_negative_label(text: str, start: int) -> bool:
    """True if the value directly follows a label like "order no." or "txn_ref": ..."""
    return bool(_PREFIX.search(text[max(0, start - 36) : start]))


def all_patterns() -> tuple[re.Pattern[str], ...]:
    return (*_SPAN_PATTERNS, _PREFIX)
