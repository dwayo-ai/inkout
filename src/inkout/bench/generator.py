"""Synthetic labelled documents: support chats, KYC forms, call transcripts, emails, logs and
JSON tool calls, in English plus German, French, Spanish, Italian and Hinglish phrasing.

Every document mixes real-looking personal data (with valid checksums) and hard negatives:
order and invoice numbers, timestamps, UUIDs, version strings, tracking numbers and bare
numbers. Output is fully determined by the seed.
"""

from __future__ import annotations

import random
import re
import uuid
from dataclasses import dataclass, field

from inkout.bench import values as gen
from inkout.validators import luhn_check_digit

SLOT = re.compile(r"\[\[([A-Za-z_0-9:]+)\]\]")


@dataclass(slots=True)
class Doc:
    text: str
    kind: str
    region: str
    spans: list[tuple[int, int, str]] = field(default_factory=list)  # (start, end, entity)
    negatives: list[tuple[int, int, str]] = field(default_factory=list)  # (start, end, kind)


# ---------------------------------------------------------------- hard negatives


def _neg(kind: str, rng: random.Random) -> str:
    if kind == "order":
        n = rng.choice([8, 9, 10, 11, 12, 13])
        s = gen.digits(rng, n)
        if rng.random() < 0.3 and n >= 13:  # a reference that happens to be Luhn-valid
            s = s[:-1] + luhn_check_digit(s[:-1])
        return s
    if kind == "invoice":
        return rng.choice(
            [
                f"INV-2026-{rng.randint(1, 999999):06d}",
                f"{rng.randint(10_000_000, 99_999_999)}",
                f"FA{gen.digits(rng, 9)}",
            ]
        )
    if kind == "timestamp":
        y, mo, d = rng.randint(2022, 2026), rng.randint(1, 12), rng.randint(1, 28)
        h, mi, sec = rng.randint(0, 23), rng.randint(0, 59), rng.randint(0, 59)
        return rng.choice(
            [
                f"{y}-{mo:02d}-{d:02d}T{h:02d}:{mi:02d}:{sec:02d}Z",
                f"{y}-{mo:02d}-{d:02d} {h:02d}:{mi:02d}:{sec:02d}",
                f"{y}{mo:02d}{d:02d}{h:02d}{mi:02d}{sec:02d}",
                f"{d:02d}/{mo:02d}/{y} {h:02d}:{mi:02d}",
            ]
        )
    if kind == "epoch":
        return str(rng.randint(1_600_000_000, 1_790_000_000))
    if kind == "date":
        return rng.choice(
            [
                f"{rng.randint(1, 28):02d}/{rng.randint(1, 12):02d}/{rng.randint(2022, 2026)}",
                f"{rng.randint(2022, 2026)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            ]
        )
    if kind == "uuid":
        return str(uuid.UUID(int=rng.getrandbits(128), version=4))
    if kind == "version":
        return rng.choice(
            [
                f"v{rng.randint(1, 9)}.{rng.randint(0, 30)}.{rng.randint(0, 20)}.{rng.randint(0, 9)}",
                f"version {rng.randint(1, 9)}.{rng.randint(0, 9)}.{rng.randint(0, 9)}.{rng.randint(0, 9)}",
            ]
        )
    if kind == "tracking":
        return rng.choice(
            [
                f"1Z{gen.letters(rng, 2)}{gen.digits(rng, 1)}{gen.letters(rng, 2)}{gen.digits(rng, 10)}",
                f"{gen.digits(rng, 12)}",
                f"AWB{gen.digits(rng, 11)}",
            ]
        )
    if kind == "sku":
        return f"SKU-{gen.digits(rng, 5)}-{gen.digits(rng, 5)}"
    if kind == "hash":
        return "".join(rng.choice("0123456789abcdef") for _ in range(40))
    return rng.choice(
        [
            f"{rng.randint(1, 9)},{gen.digits(rng, 3)},{gen.digits(rng, 3)}",
            f"{rng.randint(100000, 99999999)}",
            f"{gen.digits(rng, 9)}",
        ]
    )  # bare


# ---------------------------------------------------------------- templates

US_TEMPLATES = [
    (
        "support_chat",
        "Hi, I can't log in. My SSN on file is [[US_SSN]]. Please call me at [[US_PHONE]] or email [[EMAIL_ADDRESS]]. Order [[NEG:order]] never arrived.",
    ),
    (
        "kyc_form",
        "Applicant: [[NAME]]\nSSN: [[US_SSN]]\nDOB: [[DATE_OF_BIRTH]]\nPhone: [[US_PHONE]]\nEmployer EIN: [[US_EIN]]\nRouting number: [[US_ROUTING]]\nSubmitted: [[NEG:timestamp]]",
    ),
    (
        "call_transcript",
        "Agent: Thanks for calling. Can I get the card number? Customer: Sure, it's [[CREDIT_CARD]], expires 04/29. Agent: And a callback number? Customer: [[US_PHONE]].",
    ),
    (
        "email",
        "Subject: Medicare claim\n\nHello team,\nPatient [[NAME]], Medicare ID [[US_MBI]], date of birth [[DATE_OF_BIRTH]]. Please reply to [[EMAIL_ADDRESS]]. Ticket [[NEG:order]].",
    ),
    (
        "json_tool_call",
        '{"name": "lookup_customer", "arguments": {"ssn": "[[US_SSN]]", "email": "[[EMAIL_ADDRESS]]", "request_id": "[[NEG:uuid]]"}}',
    ),
    (
        "support_chat",
        "Customer record [[US_SSN]] was reviewed on [[NEG:date]]; ITIN [[US_ITIN]] on file. Tracking [[NEG:tracking]].",
    ),
    (
        "log",
        "[[NEG:timestamp]] INFO login ok ip=[[IP_ADDRESS]] user=[[EMAIL_ADDRESS]] build [[NEG:version]]",
    ),
    (
        "email",
        "Paid with [[CREDIT_CARD]] on [[NEG:date]], invoice [[NEG:invoice]]. Thanks, [[NAME]]",
    ),
    ("log", "export OPENAI_API_KEY=[[API_KEY]]  # temporary, rotate after demo"),
]
IN_TEMPLATES = [
    (
        "kyc_form",
        "Name: [[NAME]]\nAadhaar No: [[IN_AADHAAR]]\nPAN: [[IN_PAN]]\nMobile: [[IN_PHONE]]\nA/c No: [[IN_BANK_ACCOUNT]]  IFSC: [[IN_IFSC]]\nPIN: [[IN_PIN_CODE]]",
    ),
    (
        "support_chat",
        "Mera mobile no [[IN_PHONE]] hai aur aadhaar [[IN_AADHAAR]]. Paisa [[IN_UPI_ID]] pe bhej do, order [[NEG:order]] ka refund chahiye.",
    ),
    (
        "email",
        "Please share GSTIN [[IN_GSTIN]] and PAN [[IN_PAN]] for invoice [[NEG:invoice]]. Contact [[EMAIL_ADDRESS]] or [[IN_PHONE]].",
    ),
    (
        "call_transcript",
        "Agent: Kindly confirm your registered number. Customer: haan, mobile [[IN_PHONE]]. Agent: Aadhaar? Customer: masked [[IN_AADHAAR_MASKED]].",
    ),
    (
        "email",
        "Dear Sir, voter id [[IN_VOTER_ID]] and passport no [[IN_PASSPORT]] attached; ABHA [[IN_ABHA]]. DOB: [[DATE_OF_BIRTH]].",
    ),
    (
        "json_tool_call",
        '{"tool": "verify_upi", "arguments": {"vpa": "[[IN_UPI_ID]]", "pan": "[[IN_PAN]]", "txn_ref": "[[NEG:order]]"}}',
    ),
    (
        "support_chat",
        "Beneficiary added: [[IN_UPI_ID]]. Customer [[IN_AADHAAR]] verified. Ref [[NEG:tracking]].",
    ),
    ("log", "[[NEG:epoch]] kyc ok pan=[[IN_PAN]] ip=[[IP_ADDRESS]] sku [[NEG:sku]]"),
    (
        "support_chat",
        "Bhaiya mera account number [[IN_BANK_ACCOUNT]] hai, ifsc [[IN_IFSC]]. Mujhe call karo [[IN_PHONE]] par.",
    ),
]
EU_TEMPLATES = [
    (
        "email",
        "Bitte senden Sie die Rechnung [[NEG:invoice]] an [[EMAIL_ADDRESS]]. USt-IdNr.: [[EU_VAT]], IBAN [[IBAN_CODE]], Steuer-ID [[DE_TAX_ID]].",
    ),
    (
        "support_chat",
        "Mon numéro de sécurité sociale est [[FR_NIR]]; vous pouvez me joindre au [[PHONE_NUMBER]]. Commande [[NEG:order]].",
    ),
    ("kyc_form", "BSN [[NL_BSN]] en IBAN [[IBAN_CODE]]. Telefoon [[PHONE_NUMBER]]."),
    ("kyc_form", "PESEL [[PL_PESEL]], IBAN [[IBAN_CODE]]. Telefon [[PHONE_NUMBER]]."),
    ("kyc_form", "NIF [[PT_NIF]], IBAN [[IBAN_CODE]]. Telemóvel [[PHONE_NUMBER]]."),
    (
        "support_chat",
        "Mi DNI es [[ES_DNI]] y mi NIE [[ES_NIE]]. Teléfono [[PHONE_NUMBER]]. Pedido [[NEG:order]].",
    ),
    (
        "email",
        "Il mio codice fiscale è [[IT_FISCAL_CODE]], partita IVA [[EU_VAT]]. Fattura [[NEG:invoice]] del [[NEG:date]].",
    ),
    ("kyc_form", "PPS number [[IE_PPSN]], phone [[PHONE_NUMBER]], email [[EMAIL_ADDRESS]]."),
    (
        "call_transcript",
        "Agent: Could you confirm the IBAN? Customer: [[IBAN_CODE]]. Agent: and the card? Customer: [[CREDIT_CARD]].",
    ),
    (
        "json_tool_call",
        '{"function": "create_invoice", "arguments": {"vat": "[[EU_VAT]]", "iban": "[[IBAN_CODE]]", "customer_ip": "[[IP_ADDRESS]]", "id": "[[NEG:uuid]]"}}',
    ),
    ("log", "[[NEG:epoch]] user=[[EMAIL_ADDRESS]] ip=[[IP_ADDRESS]] version [[NEG:version]]"),
    (
        "support_chat",
        "Customer [[DE_TAX_ID]] confirmed by phone [[PHONE_NUMBER]]; IBAN on record [[IBAN_CODE]].",
    ),
]
UK_TEMPLATES = [
    ("kyc_form", "NI number [[UK_NINO]], NHS number [[UK_NHS]], mobile [[PHONE_NUMBER]]."),
    (
        "email",
        "Patient [[NAME]] (NHS [[UK_NHS]]) born [[DATE_OF_BIRTH]]. Reply to [[EMAIL_ADDRESS]].",
    ),
]
NEGATIVE_ONLY = [
    (
        "log",
        "Processed [[NEG:bare]] requests in build [[NEG:version]] at [[NEG:timestamp]]; commit [[NEG:hash]].",
    ),
    (
        "support_chat",
        "Your order [[NEG:order]] shipped on [[NEG:date]]. Tracking number [[NEG:tracking]]. Invoice [[NEG:invoice]].",
    ),
    (
        "json_tool_call",
        '{"request_id": "[[NEG:uuid]]", "created": [[NEG:epoch]], "sku": "[[NEG:sku]]"}',
    ),
    (
        "log",
        "[[NEG:timestamp]] job [[NEG:order]] finished; ref [[NEG:invoice]]; payload [[NEG:hash]]",
    ),
]

_TEMPLATES = {"US": US_TEMPLATES, "IN": IN_TEMPLATES, "EU": EU_TEMPLATES, "UK": UK_TEMPLATES}


def _fill(
    template: str, rng: random.Random
) -> tuple[str, list[tuple[int, int, str]], list[tuple[int, int, str]]]:
    out: list[str] = []
    spans: list[tuple[int, int, str]] = []
    negatives: list[tuple[int, int, str]] = []
    pos, size = 0, 0
    for m in SLOT.finditer(template):
        literal = template[pos : m.start()]
        out.append(literal)
        size += len(literal)
        slot = m.group(1)
        if slot == "NAME":
            surface = gen.person_name(rng)
        elif slot.startswith("NEG:"):
            surface = _neg(slot[4:], rng)
            negatives.append((size, size + len(surface), slot[4:]))
        else:
            surface = gen.GENERATORS[slot](rng)
            spans.append((size, size + len(surface), slot))
        out.append(surface)
        size += len(surface)
        pos = m.end()
    out.append(template[pos:])
    return "".join(out), spans, negatives


def generate(
    n: int,
    seed: int = 7,
    regions: tuple[str, ...] = ("US", "EU", "IN", "UK"),
    negative_share: float = 0.15,
) -> list[Doc]:
    rng = random.Random(seed)
    docs: list[Doc] = []
    for _ in range(n):
        if rng.random() < negative_share:
            kind, template = rng.choice(NEGATIVE_ONLY)
            region = "NONE"
        else:
            region = rng.choice([r for r in regions if r in _TEMPLATES])
            kind, template = rng.choice(_TEMPLATES[region])
        text, spans, negatives = _fill(template, rng)
        docs.append(Doc(text, kind, region, spans, negatives))
    return docs


def long_document(
    rng: random.Random, target_chars: int = 2000, regions: tuple[str, ...] = ("US", "EU", "IN")
) -> str:
    """About ``target_chars`` of mixed text, for latency measurements."""
    parts: list[str] = []
    size = 0
    while size < target_chars:
        region = rng.choice([r for r in regions if r in _TEMPLATES])
        text, _, _ = _fill(rng.choice(_TEMPLATES[region])[1], rng)
        parts.append(text)
        size += len(text) + 2
    return "\n\n".join(parts)
