"""Regulation profiles: which entities to catch and how to tag them.

The tags are labels for triage. They are not a legal determination, and a profile does
not make an application compliant with anything.
"""

from __future__ import annotations

from dataclasses import dataclass

# Neutral category for each entity, used when no profile is set.
CATEGORY: dict[str, str] = {
    "EMAIL_ADDRESS": "contact",
    "PHONE_NUMBER": "contact",
    "US_PHONE": "contact",
    "IN_PHONE": "contact",
    "IP_ADDRESS": "online_identifier",
    "API_KEY": "credential",
    "CREDIT_CARD": "financial",
    "IBAN_CODE": "financial",
    "US_ROUTING": "financial",
    "IN_BANK_ACCOUNT": "financial",
    "IN_UPI_ID": "financial",
    "IN_IFSC": "financial",
    "DATE_OF_BIRTH": "date_of_birth",
    "PERSON": "name",
    "ADDRESS": "location",
    "IN_PIN_CODE": "location",
    "US_SSN": "government_id",
    "US_ITIN": "government_id",
    "US_PASSPORT": "government_id",
    "IN_AADHAAR": "government_id",
    "IN_AADHAAR_MASKED": "government_id",
    "IN_PAN": "government_id",
    "IN_VOTER_ID": "government_id",
    "IN_PASSPORT": "government_id",
    "DE_TAX_ID": "government_id",
    "FR_NIR": "government_id",
    "NL_BSN": "government_id",
    "GR_AFM": "government_id",
    "GR_AMKA": "government_id",
    "ES_DNI": "government_id",
    "ES_NIE": "government_id",
    "IT_FISCAL_CODE": "government_id",
    "IE_PPSN": "government_id",
    "UK_NINO": "government_id",
    "US_EIN": "tax_registration",
    "IN_GSTIN": "tax_registration",
    "EU_VAT": "tax_registration",
    "US_MBI": "health",
    "IN_ABHA": "health",
    "UK_NHS": "health",
}

_GLOBAL = {
    "EMAIL_ADDRESS", "CREDIT_CARD", "IBAN_CODE", "PHONE_NUMBER", "IP_ADDRESS", "API_KEY",
    "DATE_OF_BIRTH", "PERSON", "ADDRESS",
}  # fmt: skip
_IN = {e for e in CATEGORY if e.startswith("IN_")}
_EU = {
    "EU_VAT", "DE_TAX_ID", "FR_NIR", "NL_BSN", "ES_DNI", "ES_NIE", "IT_FISCAL_CODE", "IE_PPSN",
    "UK_NINO", "UK_NHS",
    "GR_AMKA",
    "GR_AFM",
}  # fmt: skip

_LABELS = {
    "contact": "Contact information",
    "online_identifier": "Online identifier",
    "credential": "Authentication credential",
    "financial": "Financial information",
    "date_of_birth": "Date of birth",
    "name": "Name",
    "location": "Location or address",
    "government_id": "Government identifier",
    "tax_registration": "Tax registration number",
    "health": "Health data",
}


@dataclass(frozen=True, slots=True)
class Profile:
    name: str
    description: str
    entities: frozenset[str]
    tags: dict[str, str]

    def tag(self, entity: str) -> str:
        return self.tags.get(entity, _LABELS.get(CATEGORY.get(entity, ""), "Personal data"))


def category_of(entity: str) -> str:
    return CATEGORY.get(entity, "other")


_GDPR_BY_CATEGORY = {
    "government_id": "National identification number (Art. 87)",
    "health": "Special category: health data (Art. 9)",
    "online_identifier": "Online identifier (Art. 4(1), Recital 30)",
}

_HIPAA_TAGS = {
    "PERSON": "Names",
    "ADDRESS": "Geographic subdivisions smaller than a state",
    "DATE_OF_BIRTH": "Dates directly related to an individual",
    "PHONE_NUMBER": "Telephone numbers",
    "US_PHONE": "Telephone numbers",
    "EMAIL_ADDRESS": "Email addresses",
    "US_SSN": "Social Security numbers",
    "US_ITIN": "Social Security numbers",
    "US_MBI": "Health plan beneficiary numbers",
    "CREDIT_CARD": "Account numbers",
    "IBAN_CODE": "Account numbers",
    "US_ROUTING": "Account numbers",
    "IP_ADDRESS": "IP addresses",
    "API_KEY": "Any other unique identifying number or code",
    "US_PASSPORT": "Certificate or license numbers",
}

PROFILES: dict[str, Profile] = {
    "dpdp": Profile(
        "dpdp",
        "India's Digital Personal Data Protection Act 2023: Indian identifiers plus global ones",
        frozenset(_GLOBAL | _IN),
        {},
    ),
    "gdpr": Profile(
        "gdpr",
        "EU GDPR: EU and UK identifiers plus global ones",
        frozenset(_GLOBAL | _EU),
        {e: _GDPR_BY_CATEGORY[c] for e, c in CATEGORY.items() if c in _GDPR_BY_CATEGORY}
        | {e: "Personal data (Art. 4(1))" for e, c in CATEGORY.items() if c not in _GDPR_BY_CATEGORY},
    ),
    "hipaa": Profile(
        "hipaa",
        "US HIPAA Safe Harbor identifiers that inkout can detect",
        frozenset(_HIPAA_TAGS),
        _HIPAA_TAGS,
    ),
}


def get_profile(name: str | None) -> Profile | None:
    if name is None:
        return None
    try:
        return PROFILES[name.lower()]
    except KeyError:
        raise ValueError(f"unknown profile {name!r}; choose from {sorted(PROFILES)}") from None
