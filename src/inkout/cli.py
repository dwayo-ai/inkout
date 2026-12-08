"""Command line: ``inkout scan``, ``inkout redact``, ``inkout bench`` and ``inkout coverage``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from inkout import __version__
from inkout.scrubber import Scrubber
from inkout.vault import Vault


def _read(path: str | None) -> str:
    if path in (None, "-"):
        return sys.stdin.read()
    return Path(str(path)).read_text(encoding="utf-8")


def _regions(value: str) -> list[str]:
    return [r.strip().upper() for r in value.split(",") if r.strip()]


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--regions", default="US,EU,IN", type=_regions, help="comma list of US, EU, IN, UK")
    p.add_argument("--format", choices=["json", "text"], default="text", dest="fmt")
    p.add_argument("--profile", choices=["dpdp", "gdpr", "hipaa"], default=None)


def _scan(args: argparse.Namespace) -> int:
    scrubber = Scrubber(regions=args.regions, profile=args.profile)
    text = _read(args.file)
    findings = scrubber.find(text, min_score=0.0, resolve=False) if args.debug else scrubber.find(text)
    # Never print the matched values: entity, offsets, score and detector only.
    rows = [
        {"entity": f.entity, "start": f.start, "end": f.end, "score": round(f.score, 2),
         "validated": f.validated, "detector": f.detector}
        for f in findings
    ]  # fmt: skip
    if args.fmt == "json":
        print(json.dumps({"findings": rows, "count": len(rows)}, indent=2))
    else:
        for r in rows:
            print(f"{r['entity']:<20} {r['start']:>6}-{r['end']:<6} score={r['score']:.2f} {r['detector']}")
        print(f"{len(rows)} finding(s)", file=sys.stderr)
    return 1 if rows and args.fail_on_findings else 0


def _redact(args: argparse.Namespace) -> int:
    operators = {"*": args.operator} if args.operator else None
    scrubber = Scrubber(regions=args.regions, profile=args.profile, operators=operators)
    result = scrubber.redact(_read(args.file))
    if args.vault_out:
        key = Path(args.key_file).read_text().strip() if args.key_file else None
        Path(args.vault_out).write_text(
            result.vault.to_json(key=key, allow_full_aadhaar=args.allow_full_aadhaar), encoding="utf-8"
        )
        Path(args.vault_out).chmod(0o600)
    if args.fmt == "json":
        print(
            json.dumps(
                {"text": result.text, "report": result.report.to_dict()},
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        sys.stdout.write(result.text)
        print(f"\n{result.report.total} value(s) replaced", file=sys.stderr)
    return 0


def _restore(args: argparse.Namespace) -> int:
    key = Path(args.key_file).read_text().strip() if args.key_file else None
    vault = Vault.from_json(Path(args.vault).read_text(encoding="utf-8"), key=key, reveal=args.reveal)
    sys.stdout.write(Scrubber.restore(_read(args.file), vault))
    return 0


def _bench(args: argparse.Namespace) -> int:
    from inkout.bench import runner

    result = runner.run(
        docs=args.docs, seed=args.seed, regions=tuple(args.regions), latency=not args.no_latency
    )
    if args.fmt == "json":
        print(json.dumps(runner.to_dict(result), indent=2))
    else:
        print(runner.to_markdown(result))
        if args.show_misses:
            print("\n".join(result.misses))
    return 0


def _coverage(args: argparse.Namespace) -> int:
    from inkout.detectors import builtin_detectors

    rows = [
        "| Region | Entity | Format | Validation | Priority |",
        "| --- | --- | --- | --- | --- |",
    ]
    seen: set[tuple[str, str, str]] = set()
    for d in builtin_detectors():
        key = (d.label, d.entity, d.fmt)
        if key not in seen:
            seen.add(key)
            rows.append(f"| {d.label} | {d.entity} | {d.fmt} | {d.validation} | {d.tier} |")
    rows.append("| Global | PERSON | Names, any script | NER extra only | P0 (extra) |")
    rows.append("| Global | ADDRESS | Street addresses | NER extra | P1 (extra) |")
    print("\n".join(rows))
    return 0


def _use_utf8() -> None:
    """Read and write UTF-8 whatever the platform default is (Windows pipes use cp1252)."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    _use_utf8()
    parser = argparse.ArgumentParser(
        prog="inkout", description="Ink out personal data before it reaches the LLM."
    )
    parser.add_argument("--version", action="version", version=f"inkout {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("scan", help="list findings (entity and offsets only, never the values)")
    p.add_argument("file", nargs="?", help="file to scan, or - for stdin")
    _add_common(p)
    p.add_argument("--debug", action="store_true", help="include candidates below the threshold")
    p.add_argument("--fail-on-findings", action="store_true", help="exit 1 if anything is found (for CI)")
    p.set_defaults(run=_scan)

    p = sub.add_parser("redact", help="replace personal data with placeholders")
    p.add_argument("file", nargs="?", help="file to redact, or - for stdin")
    _add_common(p)
    p.add_argument("--operator", choices=["replace", "mask", "hash", "drop"], default=None)
    p.add_argument("--vault-out", help="write the vault (needed to restore) to this file, mode 600")
    p.add_argument("--key-file", help="file holding a key from `Vault.generate_key()`; encrypts the vault")
    p.add_argument(
        "--allow-full-aadhaar",
        action="store_true",
        help="save full Aadhaar numbers in the vault file (default: masked as XXXX XXXX 1234)",
    )
    p.set_defaults(run=_redact)

    p = sub.add_parser("restore", help="put real values back using a vault file")
    p.add_argument("file", nargs="?", help="text to restore, or - for stdin")
    p.add_argument("--vault", required=True)
    p.add_argument("--key-file")
    p.add_argument(
        "--reveal",
        action="append",
        default=[],
        metavar="ENTITY",
        help="restore this entity in full, for example IN_AADHAAR (default: Aadhaar stays masked)",
    )
    p.set_defaults(run=_restore)

    p = sub.add_parser("bench", help="run the synthetic accuracy and speed benchmark")
    p.add_argument("--docs", type=int, default=2000)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--regions", default="US,EU,IN,UK", type=_regions)
    p.add_argument("--format", choices=["json", "text"], default="text", dest="fmt")
    p.add_argument("--no-latency", action="store_true")
    p.add_argument("--show-misses", action="store_true")
    p.set_defaults(run=_bench)

    p = sub.add_parser("coverage", help="print the entity coverage table as Markdown")
    p.set_defaults(run=_coverage)

    args = parser.parse_args(argv)
    return int(args.run(args))


if __name__ == "__main__":
    raise SystemExit(main())
