"""Regenerate the generated sections of README.md: the coverage table and the benchmark.

    python scripts/update_readme.py            # rewrite README.md
    python scripts/update_readme.py --check    # exit 1 if README.md is out of date (CI)
    python scripts/update_readme.py --print    # print the benchmark section only

The benchmark section holds accuracy only. Latency depends on the machine and is reported
by `inkout bench` and by the CI job, not frozen into the README.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SECTIONS = {
    "coverage": ["coverage"],
    "bench": ["bench", "--docs", "2000", "--seed", "7", "--no-latency"],
}


def run(args: list[str]) -> str:
    out = subprocess.run(
        [sys.executable, "-m", "inkout.cli", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        cwd=ROOT,
    )
    return out.stdout.strip()


def replace(text: str, name: str, body: str) -> str:
    pattern = re.compile(rf"(<!-- {name}:start -->).*?(<!-- {name}:end -->)", re.DOTALL)
    if not pattern.search(text):
        raise SystemExit(f"README.md has no <!-- {name}:start --> ... <!-- {name}:end --> markers")
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(2)}", text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--print", action="store_true", dest="show")
    args = parser.parse_args()
    if args.show:
        print(run(SECTIONS["bench"]))
        return 0
    text = original = README.read_text(encoding="utf-8")
    for name, command in SECTIONS.items():
        text = replace(text, name, run(command))
    if args.check:
        if text != original:
            print("README.md is out of date: run `python scripts/update_readme.py`", file=sys.stderr)
            return 1
        return 0
    README.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
