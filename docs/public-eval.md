# Public-dataset evaluation

This is the check we could not run on our own synthetic benchmark: documents and labels that **nobody on the inkout team wrote**. It uses two Apache-2.0 datasets from Gretel (`gretelai/synthetic_pii_finance_multilingual`, six languages, and `gretelai/gretel-pii-masking-en-v1`). Reproduce it with `scripts/eval_public.py`.

We did not use the ai4privacy `pii-masking-300k` dataset. Its license is non-commercial and asks companies to get permission first.

## What to take from it

- **inkout does not look as good here as on its own benchmark, and that is the useful result.** On the labels both tools can produce, inkout found 65.5% of gold spans at 74.4% precision. Presidio with country recognizers at its 0.5 threshold found 53.8% at 66.4%. At threshold 0.0 Presidio finds slightly more (71.7%) but precision falls to 9.7%.
- **Most of inkout's recall "misses" are values that are not valid.** The datasets are written by an LLM, and many of the labelled numbers fail their own checksum: only 46 of 96 card numbers pass Luhn, 50 of 76 IBANs pass mod 97, and 1 of 80 routing numbers passes the ABA check. inkout is built to skip those. On the checksum-valid values it found 44 of 46 cards and 46 of 50 IBANs (Presidio: 36 of 46 and 46 of 50). A real system holds real numbers, so the valid-only rows are closer to what you would see in use, but the labelled data is what it is.
- **Precision is understated for both tools.** 199 of inkout's 254 false positives are email addresses. In the examples we inspected they are real-format addresses the labels skipped, such as the second copy of an address in a markdown `mailto:` link, or `info@company.nl`. Presidio has the same issue.
- **Where inkout is clearly ahead:** phone numbers (224 of 333 against 88 of 333). **Where it is level:** emails, IP addresses and SSN-like numbers. **Where neither works:** passport numbers (0 of 45 for both) and routing numbers without context.
- **Not scored at all:** names, companies, addresses, dates, customer and employee ids. These are most of the labels in the data, and inkout's core does not claim them (names and addresses need the `ner` extra).

## How the run was set up

2,100 documents (300 from each of seven sources), sampled with seed 11 from the **test** splits. Before this run, we looked at misses on a sample of the **train** splits and fixed three general gaps: email addresses with accented domains (`expéditeur.fr`), an IPv6 address followed by a colon, and Dutch and German compound phone keywords such as "telefoonnummer". Nothing was tuned on the test split. The two splits come from the same generator, so this is a partly independent check, not a fully independent one.

Presidio ran English only, as shipped, with and without its country recognizers, and thresholds were taken from one pass at 0.0 so none was picked after seeing results.

## Results

2100 documents: finance/Dutch 300, finance/English 300, finance/France 300, finance/German 300, finance/Italian 300, finance/Spanish 300, gretel-en 300. Sampled with seed 11. Datasets: gretelai/synthetic_pii_finance_multilingual and gretelai/gretel-pii-masking-en-v1 (both Apache-2.0). Gold labels come from the datasets.

### Summary

| Setup | Recall (mapped labels) | Precision | Precision, neutral hits counted as errors | TP | neutral | FP |
| --- | --- | --- | --- | --- | --- | --- |
| inkout 0.1 (core) | 0.655 (744/1136) | 0.744 | 0.727 | 739 | 24 | 254 |
| Presidio default recognizers, threshold 0.0 | 0.708 (804/1136) | 0.444 | 0.388 | 801 | 258 | 1005 |
| Presidio default recognizers, threshold 0.3 | 0.707 (803/1136) | 0.469 | 0.430 | 800 | 154 | 907 |
| Presidio default recognizers, threshold 0.5 | 0.529 (601/1136) | 0.681 | 0.640 | 600 | 57 | 281 |
| Presidio default recognizers, threshold 0.7 | 0.475 (540/1136) | 0.670 | 0.627 | 537 | 54 | 265 |
| Presidio + country recognizers, threshold 0.0 | 0.717 (814/1136) | 0.097 | 0.083 | 811 | 1391 | 7570 |
| Presidio + country recognizers, threshold 0.3 | 0.716 (813/1136) | 0.433 | 0.395 | 810 | 180 | 1060 |
| Presidio + country recognizers, threshold 0.5 | 0.538 (611/1136) | 0.664 | 0.619 | 610 | 67 | 308 |
| Presidio + country recognizers, threshold 0.7 | 0.484 (550/1136) | 0.653 | 0.606 | 547 | 64 | 291 |

### Recall by gold label

| Gold label | Gold spans | inkout | Presidio + country, 0.5 |
| --- | --- | --- | --- |
| email | 236 | 225/236 | 225/236 |
| phone_number | 333 | 224/333 | 88/333 |
| credit_card_number | 96 | 44/96 | 39/96 |
| iban | 76 | 46/76 | 47/76 |
| ipv4 | 87 | 86/87 | 86/87 |
| ipv6 | 43 | 42/43 | 42/43 |
| ssn | 140 | 76/140 | 78/140 |
| bank_routing_number | 80 | 1/80 | 6/80 |
| passport_number | 45 | 0/45 | 0/45 |

### Recall on checksum-valid gold values only

Card numbers (Luhn), IBANs (mod 97) and routing numbers (ABA) that actually pass their checksum.

| Gold label | Valid gold spans | inkout | Presidio + country, 0.5 |
| --- | --- | --- | --- |
| credit_card_number | 46 of 96 | 44/46 | 36/46 |
| iban | 50 of 76 | 46/50 | 46/50 |
| bank_routing_number | 1 of 80 | 1/1 | 1/1 |

Gold labels neither tool is scored on (names, companies, addresses, dates, ids, secrets...): name 2388, company 1975, street_address 1357, date 553, date_of_birth 235, time 174, medical_record_number 159, customer_id 155, first_name 149, last_name 131, employee_id 109, swift_bic_code 78, bban 51, driver_license_number 47, account_pin 39, user_name 37, api_key 37, credit_card_security_code 36, date_time 34, address 34, password 28, license_plate 27, local_latlng 26, company_name 13, device_identifier 12, unique_identifier 10, account_number 7, biometric_identifier 7, vehicle_identifier 6, certificate_license_number 5, health_plan_beneficiary_number 5, country 5, national_id 4, city 4, postcode 4, coordinate 3, swift_bic 2, tax_id 1.

### inkout false positives by family

EMAIL 199, PHONE 30, IP 14, CARD 3, IBAN 2, IT_FISCAL 2, US_ROUTING 1, IN_PASSPORT 1, IN_AADHAAR 1, ES_ID 1

First 15 inkout false positives, to check whether the gold labels missed real PII:

```
EMAIL	'8 en mijn emailadres is [[[i.r.stoffelsz@email.com]]](mailto:i.r.stoffelsz@em'
EMAIL	'ffelsz@email.com](mailto:[[i.r.stoffelsz@email.com]]).\n15:36:01 - Gertz Suppo'
IP	'er: CND8734KJ3\nIP-adres: [[192.168.1.100]]\nLocatie: Kopieerruimte ('
EMAIL	'[Jasper de Vries](mailto:[[jasper.devries@company.com]])\n\n---\n\n**Agent:** Goedem'
EMAIL	' [Saskia de Jong](mailto:[[saskia.dejong@company.com]])\n\n---\n\n**Agent:** Hallo '
EMAIL	'21 10:06:00\n[Customer]: [[[customeremail@provider.com]]](mailto:customeremail@pr'
EMAIL	'ail@provider.com](mailto:[[customeremail@provider.com]])\n[Agent]: Perfect, dank '
EMAIL	'ne: +31 800 0543\nEmail: [[[verervingbelasting@belastingdienst.nl]]](mailto:verervingbelasti'
EMAIL	'lastingdienst.nl](mailto:[[verervingbelasting@belastingdienst.nl]])\n\nPlease retain this not'
EMAIL	'+31 12 345 6789\nE-mail: [[[info@chemie-bv.nl]]](mailto:info@chemie-bv.n'
EMAIL	'nfo@chemie-bv.nl](mailto:[[info@chemie-bv.nl]])\n\nVerwijzingen naar ande'
EMAIL	'verzoek per e-mail naar [[[info@helpandhope.nl]]](mailto:info@helpandhope'
EMAIL	'o@helpandhope.nl](mailto:[[info@helpandhope.nl]]).\n\nReisdocumentnummer: 1'
EMAIL	'6-12345678\nE-mailadres: [[[jan.janssen@email.com]]](mailto:jan.janssen@emai'
EMAIL	'anssen@email.com](mailto:[[jan.janssen@email.com]])\n\nIdentiteitsverificatie'
```

### inkout misses (gold spans not found)

### credit_card_number
```
'Jean Bonnin\nCreditcardnummer: [[3025 9833 0471 308]]\nCreditcardbeveiligi'
'81 Katherine well","Apt. 42","[[3752-3203-5778-035]]"'
'dietkaarten: 1\n* Kaartnummer: [[3711 6472 1147 610]] (alleen voor verifi'
'etails:\n- Credit Card Number: [[4990 4433 1878 5271]]\n- Monthly Income: €'
'er: J. Jansen\nAccount Number: [[1234 5678 9012 3456]]\nStatement Period: 0'
' as credit card numbers (e.g. [[3558 0424 9335 698]]) or street addresse'
'E OF SERV Credit_Card_Number: [[4006 8543 6875 57]]\n\n1.1. Consultant ag'
'r goals.\n\nCredit Card Number: [[2284-8497-4927-5555]] (for payment of app'
```
### phone_number
```
'3yY3y2gT8gT8gT8gT8g,10.56 LTC,[[05109946931]]\n4,02:15:00 PM,1HvUY'
' winkels\n\nVragen? Bel ons op: [[088-1234567]]\nMaandag t/m vrijdag'
'nce Tax Department at:\nPhone: [[+31 800 0543]]\nEmail: [verervingbe'
'act op met ons op:\n\nTelefoon: [[088-1234567]]\nE-mail: [salaris@te'
'7\n\nOntvanger:\nTelefoonnummer: [[[Recipient Phone Number]]]\n\nBedrag: €50,00\nVal'
'ontact op te nemen met ons op [[+31 (0)20 1234 5678]].\n\nMet vriendelijke '
'p met onze klantenservice op: [[+31 (0)88 123 4567]] of'
'onze klantenservice op nummer [[0800-12345678]]. U kunt ook een e-m'
```
### bank_routing_number
```
'jènstraat\nBankrekeningnummer: [[231066249]]\n\nDisability Informa'
'rmatie:\nBankrekeningnummer: NL[[932467074]]\nBankrekeningcode: ['
'Onze Bank\nBankrekeningnummer: [[863006100]]\nNaam: Rodrigo Valls'
' volgende bankrekeningnummer: [[451991819]].\n\nGeboortedatum: 30'
'e Bank " type="RoutingNumber">[[200612414]]</fpml:partyId>\n    '
'nbach\n  - Bankrekeningnummer: [[345478193]]\n  - Adres: Industri'
'eth Pazos\nBankrekeningnummer: [[064741944]]\nAdres: 03 Trädgårds'
"fred Bouchet's Inventory:10:5:[[574022540]]\nLIN:2:2:PO12346:Ano"
```
### email
```
'dro Asensio, Álava\n\nE-wallet: [[@LandoPG]]\n\nTransactie-PIN: 64'
'uw mobiele telefoonnummers en [[e-mailadressen]] bij uw lokale overh'
'\nTel: +31 123 456 789\nE-mail: [[[E-mailadres van het bedrijf]]]\nWebsite: <https://w'
'léphone]\n\n4. Adresse e-mail :\n[[[Veuillez fournir votre adresse e-mail]]]\n\n5. Situation prof'
'one de la société]\nCourriel : [[[Adresse courriel de la société]]]\n\nSECTION 2: Informa'
'il-Marketing: Wir werden eine [[E-Mail-Marketing-Kampagne]] durchführen, um bes'
'e einfügen]\n* E-Mail-Adresse: [[[E-Mail-Adresse bitte einfügen]]]\n\n**Angaben zur Besc'
'zzo Email Assistenza Clienti: [[assistenza@[Inserisci Nome Azienda].it]]\n\n3. Richiesta di Ri'
```
### passport_number
```
'\n:59:/CSH/123456.78EUR\n:70:/N/[[K01732921]]/Brenda F. Hall/74 R'
" the payer's passport number ([[K01732921]]), name (Brenda F. H"
'am: Joyce Evans\nPolicynummer: [[O49285977]]\nStraatadres: Peggy-'
'ope.nl).\n\nReisdocumentnummer: [[140679109]]\n\nWe hopen dat u onz'
'món Guardia (passport_number: [[X45929398]]) verwacht dat u all'
'rmans, with a passport number [[P08036246]] and a street addres'
'eerd onder het passportnummer [[B69511689]].\n\n1.3 De adresgegev'
'oonlijke identificatienummer: [[400993609]]\n\nOpleidingsgegevens'
```
### iban
```
' the following account:\nIBAN: [[NL12 INGB 0006 2345 67]]\nBIC: INGBNL2A\n\nFor '
'ens:\nNaam: Bitonic B.V.\nIBAN: [[NL12 INGB 0657 8932 12]]\n\nWij danken voor he'
': Théophile Adèle Guyot\nIBAN: [[NL23 INGB 0009 5887 6126 32]]\n\nNaar: Google Pay\nI'
'26 32\n\nNaar: Google Pay\nIBAN: [[NL89 INGB 0006 2903 0096 20]]\n\nBedankt voor het g'
'V.\nKvK-nummer: 12345678\nIBAN: [[NL99 INGB 0001 2345 67]]\n\nBovenstaande gegev'
'phone : 01 23 45 67 89\nIBAN : [[FR09 9992 8229 4177 7223 3822 07]]\n\nDéclaration du pat'
'Joost Roan Wolfswinkel\nIBAN\xa0: [[FR76 7014 4858 6919 9424 6720 8210]]\n\nDépôt initial\xa0: 4 '
'oordonnées bancaires :\nIBAN : [[FR76 1234 5678 9012 3456 7890 1234]]\nBIC/SWIFT : ABCDEFG'
```
### ssn
```
"1221XE'\nREF+PO+123456'\nLIN+1++[[ZZ 919372 T]]'\nPIA+1++LFVU8438863"
":20190201'\nQTY+123:24'\nLIN+2++[[ZZ 919372 T]]'\nPIA+1++LFVU8438863"
'\n\nNaam: Shane N. Chapman\nSSN: [[ZZ 39 31 09 T]]\n\nAdres: 67 Rambla d'
'rec-Arent",\n          "ssn": "[[741124-4622]]",\n          "street'
'rec-Arent",\n          "ssn": "[[741124-4622]]",\n          "street'
'Oever-Groote\n- Policy-Nummer: [[203011038720206]]\n- Versicherungsbegi'
'- BBAN: KPWZ1117310929\n- SSN: [[ZZ 369460 T]]\n- Address: 6 Aspsti'
'22-01-03 14:00:00,Fundraising,[[257041501411118]] 42.123987 S, 165.47'
```
### ipv6
```
'roduct? Ik heb het IPv6-adres [[908b:dc8a:447]]'
```
### ipv4
```
'ineau27, avenue de Martins4035[[155.199.43.252]]/270120Y182/270120Y1'
```
