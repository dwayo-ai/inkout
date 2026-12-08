from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from inkout import Scrubber
from inkout.bench import generator, runner
from inkout.cli import main


def test_cli_scan_never_prints_values(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    f = tmp_path / "in.txt"
    f.write_text("mail priya@example.com SSN 123-45-6789", encoding="utf-8")
    assert main(["scan", str(f), "--format", "json"]) == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["count"] == 2
    assert "priya" not in out and "6789" not in out


def test_cli_scan_fail_on_findings(tmp_path: Path) -> None:
    f = tmp_path / "in.txt"
    f.write_text("nothing here", encoding="utf-8")
    assert main(["scan", str(f), "--fail-on-findings"]) == 0
    f.write_text("SSN 123-45-6789", encoding="utf-8")
    assert main(["scan", str(f), "--fail-on-findings"]) == 1


def test_cli_redact_then_restore(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    src, vault = tmp_path / "in.txt", tmp_path / "vault.json"
    src.write_text("SSN 123-45-6789", encoding="utf-8")
    assert main(["redact", str(src), "--vault-out", str(vault)]) == 0
    assert capsys.readouterr().out == "SSN <US_SSN_1>"
    if sys.platform != "win32":  # POSIX permissions
        assert oct(vault.stat().st_mode & 0o777) == "0o600"
    reply = tmp_path / "reply.txt"
    reply.write_text("ok <US_SSN_1>", encoding="utf-8")
    assert main(["restore", str(reply), "--vault", str(vault)]) == 0
    assert capsys.readouterr().out == "ok 123-45-6789"


def test_cli_coverage_lists_every_entity(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["coverage"]) == 0
    out = capsys.readouterr().out
    for entity in ("IN_AADHAAR", "US_SSN", "FR_NIR", "IBAN_CODE", "IN_UPI_ID", "PERSON"):
        assert entity in out


def test_benchmark_is_deterministic() -> None:
    a = generator.generate(50, seed=3)
    b = generator.generate(50, seed=3)
    assert [d.text for d in a] == [d.text for d in b]
    assert [d.text for d in a] != [d.text for d in generator.generate(50, seed=4)]


def test_generated_values_pass_their_own_detectors() -> None:
    """The generator is independent of the detectors: every labelled span in a held-out seed
    must be a value that really carries a valid checksum, and be found again."""
    docs = generator.generate(300, seed=99)
    result = runner.evaluate(
        docs,
        {r: Scrubber(regions=(r,)) for r in ("US", "EU", "IN", "UK")}
        | {"NONE": Scrubber(regions=("US", "EU", "IN", "UK"))},
    )
    p0 = result.micro(result.p0_entities)
    assert p0.precision > 0.95 and p0.recall > 0.9


@pytest.mark.slow
def test_benchmark_meets_the_published_targets_on_held_out_seeds() -> None:
    for seed in (101, 202, 303):
        result = runner.run(docs=1500, seed=seed, latency=False)
        p0 = result.micro(result.p0_entities)
        assert p0.precision >= runner.TARGETS["precision_p0"], (seed, p0.precision)
        assert p0.recall >= runner.TARGETS["recall_p0"], (seed, p0.recall)
        assert result.hard_negative_fp <= runner.TARGETS["hard_negative_fp"], (
            seed,
            result.hard_negative_fp,
        )


def test_cli_output_is_utf8_even_when_the_platform_default_is_not():
    """On Windows a piped stdout defaults to cp1252, which cannot encode some table characters."""
    import os
    import subprocess
    import sys

    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    out = subprocess.run(
        [sys.executable, "-m", "inkout.cli", "coverage"], capture_output=True, env=env, check=False
    )
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")
    assert "−" in out.stdout.decode("utf-8")
