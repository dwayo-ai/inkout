"""The README's Python examples must run, and its generated tables must be current."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_python_blocks_run_in_order() -> None:
    pytest.importorskip("cryptography")
    blocks = re.findall(r"```python\n(.*?)```", README, re.DOTALL)
    runnable = [b for b in blocks if not b.lstrip().startswith("# skip")]
    assert len(runnable) >= 5
    namespace: dict[str, object] = {}
    for block in runnable:
        exec(compile(block, "README.md", "exec"), namespace)


def test_quickstart_claims_match_behaviour() -> None:
    from inkout import Scrubber

    s = Scrubber(regions=["US", "EU", "IN"], profile="dpdp")
    r = s.redact("Call Priya on +91 98765 43210, PAN ABCPE1234F")
    assert r.text == "Call Priya on <IN_PHONE_1>, PAN <IN_PAN_1>"
    assert (
        s.restore("Sure, I'll call <IN_PHONE_1> today.", r.vault) == "Sure, I'll call +91 98765 43210 today."
    )
    assert Scrubber().mask("SSN 123-45-6789") == "SSN ***-**-6789"
    assert s.mask("SSN 123-45-6789") == "SSN 123-45-6789"  # outside the dpdp profile
    chunks = ["Your SSN is <US_", "SSN_1> and mail <EMAIL", "_ADDRESS_1>."]
    r2 = Scrubber().redact("SSN 123-45-6789, mail a@example.com")
    assert (
        "".join(Scrubber.restore_stream(chunks, r2.vault))
        == "Your SSN is 123-45-6789 and mail a@example.com."
    )


@pytest.mark.slow
def test_generated_readme_sections_are_current() -> None:
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "update_readme.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, out.stderr
