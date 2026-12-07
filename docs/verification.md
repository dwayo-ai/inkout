# How the validators were checked

Checking a validator against an official page means reading the rule from the body that issues the identifier, then testing the code against every case the rule decides. That was done for three of them. The others are only checked against open-source implementations. This page says which is which. Read on 2026-12-08.

## Checked against the issuing authority's own page

| Identifier | Source | What was compared | Result |
| --- | --- | --- | --- |
| UK National Insurance number | HMRC NIM39110, <https://www.gov.uk/hmrc-internal-manuals/national-insurance-manual/nim39110> (updated 2026-11-12) | Format, barred letters in positions 1 and 2, the seven barred prefixes, suffix A to D, across all 676 two-letter prefixes | Matches. |
| US EIN | IRS prefix table, <https://www.irs.gov/businesses/small-businesses-self-employed/how-eins-are-assigned-and-valid-ein-prefixes> (reviewed 2026-11-04) | All 83 valid prefixes | Matches exactly. |
| US SSN | SSA POMS RM 10201.035, <https://secure.ssa.gov/poms.nsf/lnx/0110201035> (effective 2011-06-23) | Area 000, 666 and 900 series; group 00; serial 0000 | Matches. |

These three are locked in by `tests/test_spec_vectors.py`.

## Cross-checked against python-stdnum only (not against an official page)

Luhn and card prefixes, IBAN (mod 97 and country lengths), ABA routing, Aadhaar (Verhoeff), PAN, GSTIN, IFSC, Germany (tax ID and VAT), France (VAT and NIR), Netherlands BSN, Spain DNI, NIE and CIF, Italy (fiscal code and VAT), Ireland PPSN, UK NHS, US ITIN. python-stdnum is a well-used open-source library, so agreement is real evidence, but it is a second implementation and not the specification.

## Tried and not confirmed

| Identifier | What happened |
| --- | --- |
| US ITIN | The IRS ITIN page and the Form W-7 instructions do not state the 4th and 5th digit ranges. We use 50-65, 70-88, 90-92 and 94-99, which agrees with python-stdnum. Not confirmed from an IRS page. |
| UK NHS number | The NHS Data Dictionary returned 403. The mod 11 algorithm is cross-checked only. |
| US MBI | cms.gov returned 403 for the format document. |
| US ABA routing | The Federal Reserve pages tried returned 404, and aba.com returned 403. |
| German tax ID | The BZSt pages do not state the rules, and the official PDF could not be text-extracted. |
| GSTIN, PAN, Aadhaar | The GST portal, income tax portal and UIDAI pages reached did not contain the format or checksum rules. |
| IBAN | The SWIFT registry was not fetched. |
| Other EU national numbers | Not attempted. |

## What would close the gap

Someone with a browser can save the CMS MBI PDF, the NHS Data Dictionary NHS number page, the BZSt Allgemeinverfügung (22 July 2013) and the SWIFT IBAN registry, and drop them in a folder. A test can then be written for each in the same way as the three above. Until then, treat these validators as "agrees with python-stdnum", not "verified".
