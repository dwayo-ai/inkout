from __future__ import annotations

import sys
from importlib import metadata
from pathlib import Path

import pytest
from stdnum.be import nn as sd_nn

from inkout import Scrubber

PACK = Path(__file__).resolve().parent.parent / "examples" / "country_pack" / "src"


def test_country_pack_loads_through_the_entry_point_group(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(PACK))
    ep = metadata.EntryPoint(name="belgium", value="inkout_be:detectors", group="inkout.detectors")
    monkeypatch.setattr(metadata, "entry_points", lambda group: [ep] if group == "inkout.detectors" else [])
    s = Scrubber(regions=["EU"])
    assert "BE_NRN" in s.entities
    r = s.redact("Rijksregisternummer 85.07.30-033.28 genoteerd")
    assert r.text == "Rijksregisternummer <BE_NRN_1> genoteerd"
    assert "inkout_be" in sys.modules


def test_pack_checksum_agrees_with_stdnum(monkeypatch: pytest.MonkeyPatch) -> None:
    import random

    monkeypatch.syspath_prepend(str(PACK))
    from inkout_be import be_nrn

    rng = random.Random(5)
    for _ in range(3000):
        digits = "".join(rng.choice("0123456789") for _ in range(11))
        assert be_nrn(digits) == sd_nn.is_valid(digits), digits


def test_a_broken_plugin_does_not_break_redaction(monkeypatch: pytest.MonkeyPatch) -> None:
    ep = metadata.EntryPoint(name="broken", value="no_such_module:detectors", group="inkout.detectors")
    monkeypatch.setattr(metadata, "entry_points", lambda group: [ep])
    with pytest.warns(UserWarning, match="could not load detector plugin"):
        s = Scrubber(regions=["US"])
    assert s.redact("SSN 123-45-6789").text == "SSN <US_SSN_1>"
