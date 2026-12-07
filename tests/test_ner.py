from __future__ import annotations

import pytest

from inkout import Scrubber


class FakeNER:
    name = "fake"

    def extract(self, text: str) -> list[tuple[int, int, str, float]]:
        out = []
        for name in ("Priya Sharma", "Rahul"):
            i = text.find(name)
            if i >= 0:
                out.append((i, i + len(name), "PERSON", 0.9))
        i = text.find("12 MG Road, Pune")
        if i >= 0:
            out.append((i, i + len("12 MG Road, Pune"), "ADDRESS", 0.8))
        return out


def test_ner_backend_adds_person_and_address() -> None:
    s = Scrubber(regions=["IN"], ner=FakeNER())
    r = s.redact("Priya Sharma lives at 12 MG Road, Pune, mobile +91 98765 43210. Rahul agrees.")
    assert r.text == "<PERSON_1> lives at <ADDRESS_1>, mobile <IN_PHONE_1>. <PERSON_2> agrees."
    assert s.restore("Hi <PERSON_1>!", r.vault) == "Hi Priya Sharma!"


def test_same_name_different_case_shares_a_placeholder() -> None:
    class Names(FakeNER):
        def extract(self, text: str) -> list[tuple[int, int, str, float]]:
            return [(m, m + 5, "PERSON", 0.9) for m in range(len(text)) if text[m : m + 5].lower() == "priya"]

    r = Scrubber(ner=Names()).redact("Priya called. PRIYA again.")
    assert r.text == "<PERSON_1> called. <PERSON_1> again."


def test_structured_ids_win_over_ner_spans() -> None:
    class Greedy(FakeNER):
        def extract(self, text: str) -> list[tuple[int, int, str, float]]:
            return [(0, 9, "PERSON", 0.9)]

    assert [f.entity for f in Scrubber(ner=Greedy()).find("a@b.com x")] == ["EMAIL_ADDRESS"]


def test_core_never_imports_a_model() -> None:
    import sys

    Scrubber().redact("hello a@example.com")
    assert "gliner" not in sys.modules and "torch" not in sys.modules


def test_ner_true_without_the_extra_explains_itself() -> None:
    pytest.importorskip("inkout")
    try:
        import gliner  # noqa: F401
    except ImportError:
        with pytest.raises(ImportError, match=r"inkout\[ner\]"):
            Scrubber(ner=True)
