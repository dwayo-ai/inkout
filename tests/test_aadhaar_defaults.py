"""Aadhaar numbers are restored and saved masked unless the caller opts in by name."""

from __future__ import annotations

import json

from inkout import Scrubber, Vault, restore
from inkout.cli import main
from inkout.restore import StreamRestorer

UID = "999941057058"  # one of UIDAI's published test UIDs
TEXT = f"Aadhaar {UID} and email a@example.org"


def test_restore_masks_aadhaar_by_default():
    s = Scrubber(regions=["IN"])
    red = s.redact(TEXT)
    assert UID not in red.text
    out = restore(red.text, red.vault)
    assert "XXXX XXXX 7058" in out and UID not in out
    assert "a@example.org" in out  # other entities still come back in full


def test_reveal_restores_the_full_number():
    s = Scrubber(regions=["IN"], reveal=("IN_AADHAAR",))
    red = s.redact(TEXT)
    assert restore(red.text, red.vault) == TEXT


def test_vault_json_is_masked_unless_allowed():
    red = Scrubber(regions=["IN"]).redact(TEXT)
    saved = red.vault.to_json()
    assert UID not in saved and "9999" not in saved.replace("XXXX XXXX 7058", "")
    full = red.vault.to_json(allow_full_aadhaar=True)
    assert UID in full
    back = Vault.from_json(saved)
    assert restore(red.text, back).count("XXXX XXXX 7058") == 1
    assert "a@example.org" in restore(red.text, back)


def test_masked_export_does_not_leak_through_the_dedupe_key():
    red = Scrubber(regions=["IN"]).redact(TEXT)
    data = json.dumps(red.vault.to_dict())
    assert UID not in data and "999941057058"[:8] not in data


def test_stream_restore_masks_aadhaar():
    red = Scrubber(regions=["IN"]).redact(f"Aadhaar {UID}")
    r = StreamRestorer(red.vault)
    chunks = [red.text[i : i + 3] for i in range(0, len(red.text), 3)]
    assert UID not in "".join(r.feed(c) for c in chunks) + r.flush()


def test_already_masked_input_stays_masked():
    red = Scrubber(regions=["IN"]).redact("Aadhaar XXXX XXXX 1234")
    assert restore(red.text, red.vault) == "Aadhaar XXXX XXXX 1234"


def test_repr_and_report_never_show_the_number():
    s = Scrubber(regions=["IN"])
    red = s.redact(TEXT)
    for blob in (repr(red.vault), repr(red), repr(red.report), str(red.report.to_dict())):
        assert UID not in blob


def test_cli_masks_vault_and_restore(tmp_path, monkeypatch, capsys):
    src, vault = tmp_path / "in.txt", tmp_path / "v.json"
    src.write_text(TEXT, encoding="utf-8")
    assert main(["redact", str(src), "--vault-out", str(vault), "--regions", "IN"]) == 0
    redacted = capsys.readouterr().out
    assert UID not in vault.read_text(encoding="utf-8")
    red = tmp_path / "red.txt"
    red.write_text(redacted, encoding="utf-8")
    assert main(["restore", str(red), "--vault", str(vault)]) == 0
    assert "XXXX XXXX 7058" in capsys.readouterr().out
    assert (
        main(["redact", str(src), "--vault-out", str(vault), "--regions", "IN", "--allow-full-aadhaar"]) == 0
    )
    capsys.readouterr()
    assert UID in vault.read_text(encoding="utf-8")
    assert main(["restore", str(red), "--vault", str(vault), "--reveal", "IN_AADHAAR"]) == 0
    assert UID in capsys.readouterr().out
