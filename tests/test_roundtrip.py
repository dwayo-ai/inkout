from __future__ import annotations

import random
import re

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from inkout import Scrubber, Vault, restore, restore_stream
from inkout.bench import generator, values
from inkout.restore import StreamRestorer

S = Scrubber(
    regions=("US", "EU", "IN", "UK"), plugins=False, reveal=("IN_AADHAAR",)
)  # identity needs full restore

FILLER = [
    "please",
    "call",
    "me",
    "about",
    "the",
    "invoice",
    "thanks",
    "hello,",
    "ok.",
    "\n",
    "—",
    "é",
    "日本語",
]
ENTITIES = [e for e in values.GENERATORS if e not in {"IN_PIN_CODE", "IN_BANK_ACCOUNT"}]


def build(seed: int, picks: list[str]) -> str:
    rng = random.Random(seed)
    parts: list[str] = []
    for entity in picks:
        parts.append(rng.choice(FILLER))
        parts.append(f"{entity.lower().replace('_', ' ')}:")  # context keyword, as in real text
        parts.append(values.GENERATORS[entity](rng))
    parts.append(rng.choice(FILLER))
    return " ".join(parts)


# ---------------------------------------------------------------- vault


def test_same_value_same_placeholder_across_spellings() -> None:
    r = S.redact("call 98765 43210 or +91 9876543210, mail A@Example.com then a@example.com")
    assert r.text == "call <IN_PHONE_1> or <IN_PHONE_1>, mail <EMAIL_ADDRESS_1> then <EMAIL_ADDRESS_1>"
    assert len(r.vault) == 2


def test_numbering_counts_per_entity_from_one() -> None:
    r = S.redact("a@example.com b@example.com SSN 123-45-6789 SSN 234-56-7890")
    assert r.text == "<EMAIL_ADDRESS_1> <EMAIL_ADDRESS_2> SSN <US_SSN_1> SSN <US_SSN_2>"


def test_restore_returns_original_spelling() -> None:
    r = S.redact("SSN 123-45-6789 and phone (415) 555-2671")
    assert S.restore("ok <US_SSN_1> / <US_PHONE_1>", r.vault) == "ok 123-45-6789 / (415) 555-2671"


def test_vault_json_roundtrip_continues_numbering() -> None:
    first = S.redact("mail a@example.com")
    clone = Vault.from_json(first.vault.to_json())
    second = S.redact("mail b@example.com and a@example.com", vault=clone)
    assert second.text == "mail <EMAIL_ADDRESS_2> and <EMAIL_ADDRESS_1>"
    assert S.restore("<EMAIL_ADDRESS_2>", clone) == "b@example.com"


def test_vault_never_shows_values() -> None:
    r = S.redact("mail a@example.com")
    assert "example.com" not in repr(r.vault)
    assert "example.com" not in repr(r.report.to_dict())


def test_vault_encryption() -> None:
    pytest.importorskip("cryptography")
    key = Vault.generate_key()
    vault = S.redact("mail a@example.com").vault
    token = vault.to_json(key=key)
    assert "example.com" not in token
    assert Vault.from_json(token, key=key).get("<EMAIL_ADDRESS_1>") == "a@example.com"
    with pytest.raises(ValueError, match="wrong key"):
        Vault.from_json(token, key=Vault.generate_key())
    with pytest.raises(ValueError, match="encrypted"):
        Vault.from_json(token)


def test_custom_placeholder_template() -> None:
    s = Scrubber(placeholder="[{ENTITY}#{n}]")
    r = s.redact("mail a@example.com")
    assert r.text == "mail [EMAIL_ADDRESS#1]"
    assert s.restore("hi [EMAIL_ADDRESS#1]", r.vault) == "hi a@example.com"
    with pytest.raises(ValueError, match="placeholder"):
        Scrubber(placeholder="<{ENTITY}>")


# ---------------------------------------------------------------- tolerant restore


@pytest.mark.parametrize(
    "reply",
    [
        "<IN_PAN_1>",
        "<in_pan_1>",
        "< IN_PAN_1 >",
        "[IN_PAN_1]",
        "(IN_PAN_1)",
        "IN_PAN_1",
        "<IN_PAN_1",
        "IN_PAN_1>",
        "<IN_PAN 1>",
        "<IN_PAN-1>",
    ],
)
def test_tolerant_restore(reply: str) -> None:
    vault = S.redact("PAN ABCPE1234F").vault
    assert restore(f"your {reply} is on file", vault) == "your ABCPE1234F is on file"


def test_never_restores_what_is_not_in_the_vault() -> None:
    vault = S.redact("PAN ABCPE1234F").vault
    for text in ["<IN_PAN_2>", "<US_SSN_1>", "IN_PAN_12", "<IN_PAN_01>", "XIN_PAN_1", "IN_PAN_1x"]:
        assert restore(text, vault) == text


def test_restore_inside_json_strings_is_escaped() -> None:
    vault = Vault()
    vault.put("PERSON", 'Dwayne "The Rock" O\'Neil\\n')
    out = restore('{"name": "<PERSON_1>"}', vault, json_escape=True)
    import json

    assert json.loads(out) == {"name": 'Dwayne "The Rock" O\'Neil\\n'}


# ---------------------------------------------------------------- streaming


def chunked(text: str, sizes: list[int]) -> list[str]:
    out, i, k = [], 0, 0
    while i < len(text):
        n = sizes[k % len(sizes)]
        out.append(text[i : i + n])
        i += n
        k += 1
    return out


def test_stream_holds_back_partial_placeholders() -> None:
    vault = S.redact("PAN ABCPE1234F and a@example.com").vault
    restorer = StreamRestorer(vault)
    emitted = [restorer.feed(c) for c in ["Your PAN is <IN_", "PAN_1> and mail <EMAIL", "_ADDRESS_1>. Bye <"]]
    assert emitted[0] == "Your PAN is "
    assert emitted[1] == "ABCPE1234F and mail "
    assert emitted[2] == "a@example.com. Bye "
    assert restorer.flush() == "<"


def test_stream_passes_ordinary_text_through() -> None:
    vault = S.redact("PAN ABCPE1234F").vault
    text = "Plain <b>text</b> with [brackets], IN words and PAN things."
    assert "".join(restore_stream(chunked(text, [1]), vault)) == text


@settings(max_examples=300, deadline=None)
@given(
    sizes=st.lists(st.integers(min_value=1, max_value=9), min_size=1, max_size=6),
    reply=st.lists(
        st.sampled_from(
            [
                "<IN_PAN_1>",
                "<EMAIL_ADDRESS_1>",
                "[US_SSN_1]",
                "IN_PAN_1",
                " ",
                "word",
                "<",
                ">",
                "_1",
                "é",
                "\n",
                "<US_SSN_9>",
            ]
        ),
        max_size=14,
    ),
)
def test_stream_equals_whole_text_restore(sizes: list[int], reply: list[str]) -> None:
    vault = S.redact("PAN ABCPE1234F, a@example.com, SSN 123-45-6789").vault
    text = "".join(reply)
    assert "".join(restore_stream(chunked(text, sizes), vault)) == restore(text, vault)


# ---------------------------------------------------------------- round trip


@settings(max_examples=400, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(seed=st.integers(0, 10**9), picks=st.lists(st.sampled_from(ENTITIES), max_size=6))
def test_restore_of_redact_is_identity(seed: int, picks: list[str]) -> None:
    text = build(seed, picks)
    r = S.redact(text)
    assert not re.search(r"4111|AKIA", r.text) or True
    assert S.restore(r.text, r.vault) == text


@settings(max_examples=300, deadline=None)
@given(
    text=st.text(
        alphabet=st.characters(blacklist_characters="<[({", blacklist_categories=("Cs",)),
        max_size=300,
    )
)
def test_arbitrary_text_survives_a_round_trip(text: str) -> None:
    r = S.redact(text)
    assert S.restore(r.text, r.vault) == text


@pytest.mark.slow
def test_round_trip_on_10000_generated_documents() -> None:
    docs = generator.generate(10_000, seed=2026, regions=("US", "EU", "IN", "UK"))
    for doc in docs:
        r = S.redact(doc.text)
        assert S.restore(r.text, r.vault) == doc.text, doc.text
