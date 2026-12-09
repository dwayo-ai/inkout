# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/) and the project uses [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- Greece: `GR_AMKA` detector for the AMKA (11 digits, birth date and Luhn check digit, keyword always required).
- Greece: `GR_AFM` detector for the AFM tax identification number (9 digits, weighted mod-11 check digit, keyword always required).

## 0.1.1 - 2026-12-08

### Changed

- Package homepage and README now link to the project page on dwayo.ai, and the README says where to get a second pair of eyes on a PII rollout.

## 0.1.0 - 2026-12-08

First public release.

### Changed

- Aadhaar numbers (`IN_AADHAAR`) are restored and saved masked (`XXXX XXXX 1234`) by default. Opt in to full values with `reveal=("IN_AADHAAR",)` on `Scrubber` or `Vault`, `to_json(allow_full_aadhaar=True)`, and the CLI flags `--reveal` and `--allow-full-aadhaar`.
- Test data uses UIDAI's published test UIDs instead of arbitrary checksum-valid numbers.

### Fixed

- The command line crashed with `UnicodeEncodeError` on Windows when output went to a pipe (cp1252). It now reads and writes UTF-8 everywhere.
- `repr()` of a `Finding` (and so of a `Redaction`) no longer prints the raw matched value.

- Email addresses with accented letters in the domain or local part (`jörg@bücher.de`) are now detected.
- An IPv6 address followed by a colon is now detected.
- Dutch and German compound phone keywords (`telefoonnummer`, `telefonnummer`, `handynummer`, `mobilnummer`) and Italian `telefono` count as phone context.

### Added

- `Scrubber`: extract, normalise, detect, resolve, transform, vault, rebuild, restore pipeline. Dependency-free core, Python 3.10 to 3.13.
- 36 entities across 38 detectors: global (email, card, IBAN, phone, IP, API keys, date of birth), US (SSN, ITIN, EIN, routing, phone, passport, MBI), India (Aadhaar and masked Aadhaar, PAN, UPI, IFSC, bank account, phone, GSTIN, PIN, voter ID, passport, ABHA), EU (VAT for 27 states with checksums for DE, FR, NL, ES, IT and IE, DE tax ID, FR NIR, NL BSN, ES DNI and NIE, IT fiscal code, IE PPSN, national phone formats) and UK (NINO, NHS).
- Checksum validators cross-checked against python-stdnum.
- Reversible vault with stable placeholders, JSON export and optional Fernet encryption (`inkout[crypt]`).
- Tolerant restore and streaming restore that holds back partial placeholders.
- OpenAI and Anthropic message-list, tool-call and JSON-argument handling; drop-in client wrappers (sync, async, streaming) for `chat.completions`, the Responses API, `messages.create` and `messages.stream()`, with an optional shared vault.
- LiteLLM proxy guardrail with an end-to-end example, and a Presidio result export.
- `dpdp`, `gdpr` and `hipaa` profiles that choose entities and tag findings.
- Optional NER interface and GLiNER adapter for names and addresses.
- `inkout scan`, `redact`, `restore`, `bench` and `coverage` commands.
- Synthetic benchmark generator and runner with hard negatives.
- Entry-point plugins (`inkout.detectors`) for third-party country packs.
- Placeholder look-alikes already present in the input are reserved so restore cannot turn user text into real values.
- Thread-safe vault, configurable `Scoring`, `max_chars` guard (`InputTooLarge`), `on_report` hook and DEBUG logging of counts.
- `scripts/eval_public.py`: scores inkout and Presidio on public Apache-2.0 PII datasets, written up in `docs/public-eval.md`.
- `docs/verification.md`, `docs/threat-model.md`, `docs/architecture.md`, `docs/roadmap.md`; `tests/test_spec_vectors.py` checks UK NINO, US EIN and US SSN rules against the issuers' own pages.
- `scripts/compare_presidio.py` and `scripts/compare_names.py`: like-for-like comparison with Presidio, written up in `docs/comparison.md`.
