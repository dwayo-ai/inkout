# Good first issues

One issue per EU country that does not have a detector yet. Each is a self-contained task: a validator, a detector, tests, a benchmark generator. See [CONTRIBUTING.md](../CONTRIBUTING.md) and `examples/country_pack`.

File them with `python scripts/file_good_first_issues.py` (needs `gh` and a logged-in account). The details below come from memory of the public specifications: **the first step of every issue is to check them against the official source**, and to cross-check with python-stdnum where it covers the ID.

## Austria: add the Sozialversicherungsnummer (social insurance number) detector (AT)

Add `AT_<ID>` for the Sozialversicherungsnummer (social insurance number).

Notes: 10 digits; the check digit is the 4th digit, weighted mod 11.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Belgium: add the Rijksregisternummer / numéro de registre national detector (BE)

Add `BE_<ID>` for the Rijksregisternummer / numéro de registre national.

Notes: 11 digits, mod-97 check; a working detector already exists in `examples/country_pack`, move it into the core and add the 2000s-born rule and tests.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Bulgaria: add the EGN (personal number) detector (BG)

Add `BG_<ID>` for the EGN (personal number).

Notes: 10 digits, birth date encoded, weighted mod 11 check.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Croatia: add the OIB (personal identification number) detector (HR)

Add `HR_<ID>` for the OIB (personal identification number).

Notes: 11 digits, ISO 7064 MOD 11,10 (the helper `iso7064_mod11_10_check` already exists).

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Cyprus: add the Tax Identification Code (TIC) detector (CY)

Add `CY_<ID>` for the Tax Identification Code (TIC).

Notes: 8 digits plus a letter.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Czech Republic: add the Rodné číslo (birth number) detector (CZ)

Add `CZ_<ID>` for the Rodné číslo (birth number).

Notes: 9 or 10 digits, birth date encoded, divisible by 11 for 10-digit numbers.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Denmark: add the CPR number detector (DK)

Add `DK_<ID>` for the CPR number.

Notes: 10 digits written DDMMYY-SSSS, birth date encoded.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Estonia: add the Isikukood (personal identification code) detector (EE)

Add `EE_<ID>` for the Isikukood (personal identification code).

Notes: 11 digits, birth date encoded, two-stage weighted mod 11.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Finland: add the Henkilötunnus (HETU) detector (FI)

Add `FI_<ID>` for the Henkilötunnus (HETU).

Notes: DDMMYY + century sign + 3 digits + check character (mod 31).

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Greece: add the AMKA and AFM detector (GR)

Add `GR_<ID>` for the AMKA and AFM.

Notes: AMKA is 11 digits with a Luhn check; AFM is 9 digits with a mod-11 check.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Hungary: add the Adóazonosító jel (tax ID) and TAJ (social security) detector (HU)

Add `HU_<ID>` for the Adóazonosító jel (tax ID) and TAJ (social security).

Notes: 10 and 9 digits with weighted checks.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Latvia: add the Personas kods detector (LV)

Add `LV_<ID>` for the Personas kods.

Notes: 11 digits, birth date encoded.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Lithuania: add the Asmens kodas detector (LT)

Add `LT_<ID>` for the Asmens kodas.

Notes: 11 digits, birth date encoded, two-stage weighted mod 11.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Luxembourg: add the Matricule (national identification number) detector (LU)

Add `LU_<ID>` for the Matricule (national identification number).

Notes: 13 digits with two check digits; verify which algorithms against the official spec.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Malta: add the ID card number detector (MT)

Add `MT_<ID>` for the ID card number.

Notes: up to 7 digits plus a letter.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Poland: add the PESEL detector (PL)

Add `PL_<ID>` for the PESEL.

Notes: 11 digits, birth date encoded, weighted mod 10 check.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Portugal: add the NIF detector (PT)

Add `PT_<ID>` for the NIF.

Notes: 9 digits, mod-11 check.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Romania: add the CNP detector (RO)

Add `RO_<ID>` for the CNP.

Notes: 13 digits, birth date encoded, weighted mod 11 control digit.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Slovakia: add the Rodné číslo (birth number) detector (SK)

Add `SK_<ID>` for the Rodné číslo (birth number).

Notes: same family as the Czech rodné číslo.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Slovenia: add the EMŠO detector (SI)

Add `SI_<ID>` for the EMŠO.

Notes: 13 digits, birth date encoded, mod 11 control digit.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`

## Sweden: add the Personnummer detector (SE)

Add `SE_<ID>` for the Personnummer.

Notes: 10 or 12 digits, Luhn on the last ten.

Checklist:

- [ ] Link the official specification and published test vectors in the PR
- [ ] Validator in `validators.py`, with a `*_check` helper
- [ ] `RegexDetector` with context keywords in the local language and English
- [ ] Tests: vectors, stdnum cross-check where available, one positive and one negative example
- [ ] Benchmark value generator and a template slot; hard negatives still at 0
- [ ] `python scripts/update_readme.py`
