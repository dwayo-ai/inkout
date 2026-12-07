# Contributing to inkout

Thanks for helping. inkout is precision-first: a false positive breaks someone's prompt, so a detector counts a match only if it passes a validator or is backed by context. Most contributions are a new country or a new ID, and this guide is for that.

## Setup

```bash
git clone https://github.com/dwayo-ai/inkout && cd inkout
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

## Add a country

1. **Find the official specification** of the ID: format, check digit or check character, and any structural rules (valid months, reserved prefixes). Link it in the PR. Official test vectors beat anything you can derive yourself.
2. **Write the validator** in `src/inkout/validators.py` as a pure function on a normalised string (ASCII digits, no separators). Add a `*_check` helper if the check digit can be computed, so the benchmark can generate valid values.
3. **Write the detector** in `src/inkout/detectors/` (see `examples/country_pack` for a complete one):

   ```python
   RegexDetector(
       "BE_NRN",  # ENTITY_ID: COUNTRY_NAME, upper case
       rf"{L}\d{{2}}[.\- ]?\d{{2}}[.\- ]?\d{{2}}[.\- ]?\d{{3}}[.\- ]?\d{{2}}{R}",
       _validate,  # raw match -> True (validated), False (format only), None (reject)
       region="EU",
       label="Belgium",
       fmt="11 digits",
       validation="Mod-97 check",
       keyword_group="",  # context keywords, see src/inkout/context.py
       weak="ungrouped",  # see below
   )
   ```

   - Return `True` only when a checksum or strict rule passed. Return `False` for "looks right, needs a keyword". Return `None` to reject.
   - Use the `L` and `R` boundary fragments so the ID is not glued to letters or digits.
   - `weak="ungrouped"` for IDs whose only protection is a single check digit (a bare run of digits then needs a keyword); `weak="always"` if the ID always needs context.
   - Write every regex so it cannot backtrack catastrophically: bounded quantifiers, no nested unbounded ones. `tests/test_redos.py` runs every pattern on adversarial input and fails slow ones.
4. **Add context keywords** for the ID in `src/inkout/context.py`, in the local language and in English.
5. **Register it** in the country's tuple (`detectors/eu.py`, `us.py` or `india.py`), or ship it as a separate package (below).
6. **Test it:**
   - published test vectors (valid and invalid) in `tests/test_validators.py`;
   - a cross-check against [python-stdnum](https://arthurdejong.org/python-stdnum/) on thousands of random inputs, if stdnum covers the ID. Where you deliberately differ from stdnum, say why in a comment;
   - a positive and a negative example in `tests/test_detectors.py`.
7. **Add it to the benchmark:** a value generator in `src/inkout/bench/values.py` that builds valid values with the check digit, and a slot in a template in `src/inkout/bench/generator.py`. Then run `inkout bench` and confirm precision on hard negatives did not move.
8. **Regenerate the README tables:** `python scripts/update_readme.py`.

### Shipping a country pack as its own package

You do not need to fork. Publish a package that exposes detectors through the `inkout.detectors` entry point:

```toml
[project.entry-points."inkout.detectors"]
belgium = "inkout_be:detectors"      # a callable returning a list of Detector, or a Detector
```

`examples/country_pack` is a working template, and `tests/test_plugins.py` shows how it loads. A broken plugin is skipped with a warning, never a crash.

## Rules that keep the benchmark honest

- Generate values with valid checksums. **Never use real people's data**, not even from public sources.
- **Aadhaar-format numbers**: in committed files use UIDAI's published test UIDs (`999941057058`, `999990501894`, `999999990019`) or a number with a wrong check digit. Checksum-valid numbers starting 2 to 9 may belong to real people, so generate them at run time in memory and never write, log or commit them (watch pytest parameter IDs and CI output).
- Add hard negatives when you add an ID that looks like something common (order numbers, dates, phone numbers).
- Do not tune rules against a seed you then report. Check with the held-out seeds `101`, `202` and `303`.
- Do not claim legal compliance anywhere: not in the README, docstrings or issue replies.

## Pull requests

- Keep them small and focused: one ID, or one fix.
- `ruff`, `mypy --strict` and `pytest` must pass, on Python 3.10 to 3.13.
- Never log or print raw matched values, in code or in tests' failure messages beyond synthetic data.
- Update `CHANGELOG.md` under "Unreleased".

## Reporting security issues

See [SECURITY.md](SECURITY.md). Please do not open a public issue for them.
