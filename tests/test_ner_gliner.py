"""Runs the real GLiNER model. Skipped unless gliner is installed and INKOUT_TEST_MODELS=1,
because it downloads about a gigabyte on first use."""

from __future__ import annotations

import os

import pytest

pytest.importorskip("gliner")
pytestmark = pytest.mark.skipif(
    os.environ.get("INKOUT_TEST_MODELS") != "1",
    reason="set INKOUT_TEST_MODELS=1 to download and run the model",
)

from inkout import Scrubber  # noqa: E402


def test_gliner_finds_names_and_addresses_and_restores() -> None:
    s = Scrubber(regions=["IN"], ner=True)
    text = "Hello, this is Rahul Verma from Ahmedabad. Please update my PAN ABCPE1234F."
    r = s.redact(text)
    assert "Rahul" not in r.text and "<IN_PAN_1>" in r.text
    assert s.restore(r.text, r.vault) == text


def test_gliner_leaves_plain_text_alone() -> None:
    s = Scrubber(ner=True)
    text = "The quarterly report shows revenue growth in the enterprise segment."
    assert s.redact(text).text == text
