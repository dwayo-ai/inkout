"""File the issues in docs/good-first-issues.md on GitHub, labelled `good first issue`.

python scripts/file_good_first_issues.py --dry-run     # print what would be filed
python scripts/file_good_first_issues.py               # create them (needs `gh auth login`)
"""

from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "docs" / "good-first-issues.md"


def issues() -> list[tuple[str, str]]:
    parts = re.split(r"^## ", DOC.read_text(encoding="utf-8"), flags=re.MULTILINE)[1:]
    return [(p.split("\n", 1)[0].strip(), p.split("\n", 1)[1].strip()) for p in parts]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--repo", default="dwayo-ai/inkout")
    args = parser.parse_args()
    found = issues()
    print(f"{len(found)} issues")
    for title, body in found:
        print(f"- {title}")
        if not args.dry_run:
            subprocess.run(
                [
                    "gh",
                    "issue",
                    "create",
                    "--repo",
                    args.repo,
                    "--title",
                    title,
                    "--body",
                    body,
                    "--label",
                    "good first issue",
                ],
                check=True,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
