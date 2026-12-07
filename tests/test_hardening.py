from __future__ import annotations

import asyncio
import logging
import random
from concurrent.futures import ThreadPoolExecutor

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from inkout import Scoring, Scrubber, Vault
from inkout.bench import generator
from inkout.types import InputTooLarge, Report

S = Scrubber(regions=("US", "EU", "IN", "UK"), plugins=False)


# ---------------------------------------------------------------- placeholder spoofing


def test_literal_placeholder_in_input_is_not_restored_to_a_real_value() -> None:
    r = S.redact("literal <EMAIL_ADDRESS_1> and real a@example.com")
    assert r.text == "literal <EMAIL_ADDRESS_1> and real <EMAIL_ADDRESS_2>"
    reply = "you wrote <EMAIL_ADDRESS_1>, I will mail <EMAIL_ADDRESS_2>"
    assert S.restore(reply, r.vault) == "you wrote <EMAIL_ADDRESS_1>, I will mail a@example.com"


def test_lookalike_in_a_later_message_is_reserved_before_numbering() -> None:
    messages = [
        {"role": "user", "content": "mail a@example.com"},
        {"role": "user", "content": "and I typed <EMAIL_ADDRESS_1> by hand"},
    ]
    safe, vault = S.redact_messages(messages)
    assert safe[0]["content"] == "mail <EMAIL_ADDRESS_2>"
    assert safe[1]["content"] == "and I typed <EMAIL_ADDRESS_1> by hand"
    assert vault.get("<EMAIL_ADDRESS_1>") is None


@pytest.mark.parametrize(
    "literal", ["<email_address_1>", "[EMAIL_ADDRESS_1]", "EMAIL_ADDRESS_1", "< EMAIL_ADDRESS_1 >"]
)
def test_tolerant_spellings_of_a_literal_are_reserved_too(literal: str) -> None:
    r = S.redact(f"{literal} and a@example.com")
    assert r.vault.placeholders() == ["<EMAIL_ADDRESS_2>"]
    assert S.restore(r.text, r.vault) == f"{literal} and a@example.com"


def test_reserved_placeholders_survive_vault_serialisation() -> None:
    r = S.redact("typed <US_SSN_1> and SSN 123-45-6789")
    clone = Vault.from_json(r.vault.to_json())
    assert S.redact("SSN 234-56-7890", vault=clone).text == "SSN <US_SSN_3>"


@settings(max_examples=300, deadline=None)
@given(
    seed=st.integers(0, 10**6),
    parts=st.lists(
        st.sampled_from(
            [
                "<EMAIL_ADDRESS_1>",
                "<US_SSN_2>",
                "[IN_PAN_1]",
                "EMAIL_ADDRESS_3",
                "<CUSTOM_1>",
                "<",
                "plain",
                " ",
            ]
        ),
        max_size=8,
    ),
)
def test_round_trip_holds_with_placeholder_lookalikes_in_the_text(seed: int, parts: list[str]) -> None:
    rng = random.Random(seed)
    text = " ".join([*parts, f"mail {rng.choice(['a', 'b', 'c'])}@example.com", "SSN 123-45-6789", *parts])
    r = S.redact(text)
    assert S.restore(r.text, r.vault) == text


# ---------------------------------------------------------------- concurrency


def test_one_scrubber_shared_by_many_threads_gives_the_same_answers() -> None:
    docs = [d.text for d in generator.generate(300, seed=5)]
    expected = [S.redact(t).text for t in docs]
    with ThreadPoolExecutor(max_workers=16) as pool:
        got = list(pool.map(lambda t: S.redact(t).text, docs * 3))
    assert got == expected * 3


def test_a_shared_vault_stays_consistent_under_concurrent_writes() -> None:
    vault = Vault()
    values = [f"user{i}@example.com" for i in range(200)]
    with ThreadPoolExecutor(max_workers=16) as pool:
        placeholders = list(pool.map(lambda v: vault.put("EMAIL_ADDRESS", v), values * 4))
    assert len(vault) == 200
    assert len(set(placeholders)) == 200
    assert sorted(vault.placeholders()) == sorted(f"<EMAIL_ADDRESS_{n}>" for n in range(1, 201))
    for value, placeholder in zip(values * 4, placeholders, strict=True):
        assert vault.get(placeholder) == value


def test_asyncio_tasks_can_share_a_scrubber() -> None:
    async def one(i: int) -> str:
        await asyncio.sleep(0)
        r = S.redact(f"mail user{i}@example.com")
        await asyncio.sleep(0)
        return S.restore(r.text, r.vault)

    async def main() -> list[str]:
        return list(await asyncio.gather(*(one(i) for i in range(100))))

    assert asyncio.run(main()) == [f"mail user{i}@example.com" for i in range(100)]


# ---------------------------------------------------------------- scoring


def test_scoring_is_configurable() -> None:
    assert Scrubber(plugins=False).find("value 380001 here") == []
    loose = Scrubber(regions=["IN"], plugins=False, scoring=Scoring(format_only=0.6), threshold=0.5)
    assert any(f.entity == "IN_PIN_CODE" for f in loose.find("value 380001 here"))
    strict = Scrubber(regions=["IN"], plugins=False, scoring=Scoring(context=0.4))
    assert strict.find("pincode 380001") == []


def test_context_window_is_configurable() -> None:
    text = "pincode" + " " * 20 + "380001"
    assert [f.entity for f in Scrubber(regions=["IN"], plugins=False).find(text)] == ["IN_PIN_CODE"]
    assert Scrubber(regions=["IN"], plugins=False, scoring=Scoring(window=10)).find(text) == []


# ---------------------------------------------------------------- inputs


def test_bad_input_types_fail_loudly() -> None:
    for bad in (None, b"SSN 123-45-6789", 123):
        with pytest.raises(TypeError, match="expected str"):
            S.redact(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="expected str"):
            S.find(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="expected str"):
            S.mask(bad)  # type: ignore[arg-type]


def test_structured_input_passes_non_text_through() -> None:
    done = S.redact_json({"n": None, "ok": True, "pi": 3.14, "ssn": "123-45-6789", "raw": 7})
    assert done.value == {"n": None, "ok": True, "pi": 3.14, "ssn": "<US_SSN_1>", "raw": 7}


def test_oversized_input_is_refused_not_skipped() -> None:
    small = Scrubber(max_chars=100, plugins=False)
    with pytest.raises(InputTooLarge, match="exceeds max_chars"):
        small.redact("x" * 101 + " a@example.com")
    assert small.redact("a@example.com").text == "<EMAIL_ADDRESS_1>"
    with pytest.raises(InputTooLarge):
        small.redact_messages([{"role": "user", "content": "y" * 500}])
    assert (
        Scrubber(max_chars=None, plugins=False)
        .redact("z" * 200_000 + " a@example.com")
        .text.endswith(" <EMAIL_ADDRESS_1>")
    )
    assert isinstance(InputTooLarge("x"), ValueError)


def test_empty_and_whitespace_input() -> None:
    assert S.redact("").text == ""
    assert S.redact("   \n\t").text == "   \n\t"
    assert S.redact_messages([])[0] == []


# ---------------------------------------------------------------- observability


def test_on_report_callback_receives_counts_only() -> None:
    seen: list[Report] = []
    s = Scrubber(plugins=False, on_report=seen.append)
    s.redact("mail a@example.com and SSN 123-45-6789")
    s.redact_messages([{"role": "user", "content": "b@example.com"}])
    assert [r.counts for r in seen] == [{"EMAIL_ADDRESS": 1, "US_SSN": 1}, {"EMAIL_ADDRESS": 1}]
    assert "example.com" not in str([r.to_dict() for r in seen])


def test_logger_writes_counts_never_values(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG, logger="inkout"):
        Scrubber(plugins=False).redact("mail a@example.com SSN 123-45-6789")
    assert "EMAIL_ADDRESS" in caplog.text
    assert "example.com" not in caplog.text and "6789" not in caplog.text


def test_core_pipeline_makes_no_network_calls(monkeypatch):
    """The core must not open a socket or resolve a name, for any entry point."""
    import socket

    def blocked(*args, **kwargs):
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)

    s = Scrubber(regions=["US", "EU", "IN", "UK"], profile="dpdp")
    text = "Aadhaar 999941057058, email a@example.org, card 4111 1111 1111 1111"
    red = s.redact(text)
    assert s.restore(red.text, red.vault)
    s.redact_messages([{"role": "user", "content": text}])
    s.redact_json({"note": text})
    red.vault.to_json()
