# inkout and Presidio, measured side by side

Presidio is the established open-source PII library, so it is the fair yardstick. This page reports what we measured and where the measurement is weak. Reproduce it with `scripts/compare_presidio.py` and `scripts/compare_names.py` (both need the `inkout[presidio]` extra, a spaCy model, and for names `inkout[ner]`).

**Read this first.** The documents and the hard negatives come from inkout's own generator, written by the people who wrote inkout's detectors. That favours inkout. Presidio ran as shipped, English only, with no per-entity tuning, and Presidio is designed to be tuned. Treat the numbers as a like-for-like starting point, not a verdict.

Setup: Presidio analyzer 2.2.366, spaCy 3.8.18 with `en_core_web_lg`, inkout 0.1.0.dev0 (core, no NER), macOS on Apple M2, Python 3.12, 2,000 synthetic documents (seed 101, which was not used to tune inkout).

## Structured identifiers

Only families that every compared setup can produce are scored, so no tool is marked down for an entity it does not claim: CARD, EMAIL, IBAN, IP, PHONE, UK_NHS, US_ITIN, US_SSN.

| Setup | Precision | Recall | Hard-negative false positives (scored families) | Hard-negative hits on any entity |
| --- | --- | --- | --- | --- |
| inkout 0.1 (core) | 0.999 | 0.997 | 0.0% | 0.0% (0/2277) |
| Presidio, default, threshold 0.0 (library default) | 0.614 | 0.915 | 29.0% | 84.2% |
| Presidio, default, threshold 0.5 | 0.837 | 0.804 | 6.0% | 44.3% |
| Presidio + country recognizers, threshold 0.0 | 0.614 | 0.915 | 44.0% | 84.5% |
| Presidio + country recognizers, threshold 0.5 | 0.837 | 0.804 | 6.9% | 45.0% |

"Hits on any entity" counts Presidio flagging a hard negative as anything at all (a date, a URL, a location). It is the number that matters if you replace every hit with a placeholder. It is a harsher measure than the scored-families column.

### Country identifiers (Presidio needs extra recognizers)

DE_TAX_ID, ES_ID, IN_AADHAAR, IN_GSTIN, IN_PAN, IN_PASSPORT, IN_VOTER, IT_FISCAL, UK_NINO, US_MBI, US_ROUTING.

| Setup | Precision | Recall |
| --- | --- | --- |
| inkout 0.1 (core) | 1.000 | 0.977 |
| Presidio + country recognizers, threshold 0.0 | 0.380 | 0.945 |
| Presidio + country recognizers, threshold 0.5 | 0.938 | 0.899 |

### Per family (inkout vs Presidio with country recognizers at threshold 0.5)

| Family | inkout P | inkout R | Presidio P | Presidio R |
| --- | --- | --- | --- | --- |
| CARD | 1.00 | 1.00 | 0.87 | 0.82 |
| DE_TAX_ID | 1.00 | 0.75 | 0.70 | 0.49 |
| EMAIL | 1.00 | 1.00 | 1.00 | 1.00 |
| ES_ID | 1.00 | 1.00 | 0.96 | 1.00 |
| IBAN | 1.00 | 1.00 | 1.00 | 1.00 |
| IN_AADHAAR | 1.00 | 0.92 | 0.81 | 1.00 |
| IN_GSTIN | 1.00 | 1.00 | 1.00 | 1.00 |
| IN_PAN | 1.00 | 1.00 | 1.00 | 1.00 |
| IN_PASSPORT | 1.00 | 1.00 | 1.00 | 0.00 |
| IN_VOTER | 1.00 | 1.00 | 1.00 | 1.00 |
| IP | 1.00 | 1.00 | 0.68 | 1.00 |
| IT_FISCAL | 1.00 | 1.00 | 1.00 | 0.56 |
| PHONE | 1.00 | 1.00 | 0.62 | 0.48 |
| UK_NHS | 1.00 | 1.00 | 0.91 | 1.00 |
| UK_NINO | 1.00 | 1.00 | 1.00 | 1.00 |
| US_ITIN | 1.00 | 1.00 | 1.00 | 1.00 |
| US_MBI | 1.00 | 1.00 | 1.00 | 1.00 |
| US_ROUTING | 1.00 | 1.00 | 0.78 | 1.00 |
| US_SSN | 1.00 | 0.96 | 0.90 | 0.73 |

Where inkout is weaker: bare IDs with no nearby context word. DE_TAX_ID recall is 0.75, Aadhaar 0.92 and SSN 0.96, because inkout deliberately skips weak-checksum numbers that have no context, to avoid false positives. Presidio's Aadhaar recall is higher (1.00) at lower precision (0.81).

Not scored here: API_KEY, DATE_OF_BIRTH, EU_VAT, FR_NIR, IE_PPSN, IN_AADHAAR_MASKED, IN_ABHA, IN_BANK_ACCOUNT, IN_IFSC, IN_PIN_CODE, IN_UPI_ID, NL_BSN, US_EIN, US_PASSPORT. Some have Presidio recognizers that were not wired into this comparison.

## Speed

| | Median per dense 2 KB document |
| --- | --- |
| inkout core | 7.3 ms |
| Presidio default | 99.3 ms |
| Presidio + country recognizers | 105.5 ms |

Cold start in a new process (import, build, first call), median of 3: inkout 134 ms, Presidio 10,568 ms. These were taken in an environment with torch loaded, so inkout's 7.3 ms is slower than the 4.3 ms in the README benchmark on a clean interpreter. This is not an equal comparison either way: Presidio also runs a spaCy NER model that inkout core does not.

## Names

480 synthetic sentences: 420 with one name, 60 with none. Presidio ran spaCy `en_core_web_lg` at threshold 0.5. inkout ran with `ner=True` (`urchade/gliner_multi_pii-v1`).

| Group | Presidio recall | Presidio false alarms | inkout + GLiNER recall | inkout + GLiNER false alarms |
| --- | --- | --- | --- | --- |
| English | 59/60 | 0 | 60/60 | 0 |
| German | 56/60 | 72 | 60/60 | 0 |
| French | 56/60 | 37 | 60/60 | 0 |
| Spanish | 56/60 | 4 | 60/60 | 0 |
| Italian | 50/60 | 32 | 60/60 | 0 |
| Hinglish (Latin names) | 30/60 | 61 | 60/60 | 0 |
| Hindi (Devanagari names) | 0/60 | 13 | 0/60 | 24 |
| No person | n/a | 5 | n/a | 0 |

- Presidio: recall 0.73, precision 0.58, median 3 ms per sentence.
- inkout + GLiNER: recall 0.86, precision 0.94, median 67 ms per sentence.
- Neither finds any Devanagari name. inkout with GLiNER also raised 24 false alarms on that group. A second multilingual model, `urchade/gliner_multi-v2.1`, found 0 of 40 Devanagari names too. A third, `knowledgator/gliner-pii-base-v1.0`, could not be downloaded, so it is untested.
- GLiNER costs about 20 times more time per sentence than spaCy. If you only need names in English, Presidio's spaCy path is much cheaper.

## What this does and does not show

- It shows that, on identifiers with checksums or fixed formats, a validator-first approach with context and hard-negative rules gives far fewer false positives than Presidio's defaults on this data.
- It does not show inkout is more accurate on real documents. The data is synthetic and authored by the inkout team.
- Presidio can be tuned with allow-lists, context words and score thresholds per entity. The Presidio rows are the untuned baseline.
- Names and addresses are not solved by either tool for Indic scripts.
