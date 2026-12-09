# inkout

**Ink out personal data before it reaches the LLM. US, EU and India, reversible.**

inkout finds personal data in text and LLM messages, swaps it for placeholders before a request leaves your app, and puts the real values back in the model's reply, streamed replies included. Pure Python, no dependencies in the core install. Apache-2.0, maintained by [Dwayo AI](https://dwayo.ai).

```text
Call Priya on +91 98765 43210, PAN ABCPE1234F      →   Call Priya on <IN_PHONE_1>, PAN <IN_PAN_1>
"Sure, I'll note <IN_PHONE_1> and <IN_PAN_1>."     →   "Sure, I'll note +91 98765 43210 and ABCPE1234F."
```

- **Checksum-validated IDs.** Aadhaar (Verhoeff), PAN, UPI, IFSC, GSTIN, SSN, ABA routing, IBAN, cards, and national IDs for Germany, France, the Netherlands, Spain, Italy and Ireland. A match counts only if it passes a validator or has context, so order numbers and timestamps are not flagged.
- **Reversible.** The same value always gets the same placeholder, and the reply is restored, including placeholders split across stream chunks.
- **Reads LLM payloads.** OpenAI and Anthropic message lists, tool-call arguments and nested JSON.
- **Regulation profiles.** `dpdp`, `gdpr` and `hipaa` choose which entities to catch and tag each finding with a category.
- **Measured.** A published benchmark with precision and recall per entity, regenerated in CI. See [what it does and does not show](#benchmark).

> **inkout is not a compliance product.** Detection is never 100%. See [Limitations](#limitations) before relying on it.

## Install

```bash
pip install inkout                 # core: no third-party dependencies
pip install "inkout[openai]"       # also: [anthropic] [litellm] [presidio] [crypt] [ner] [all]
```

Python 3.10 to 3.13.

## Quickstart

```python
from inkout import Scrubber

s = Scrubber(regions=["US", "EU", "IN"], profile="dpdp")  # profile is optional

r = s.redact("Call Priya on +91 98765 43210, PAN ABCPE1234F")
r.text  # 'Call Priya on <IN_PHONE_1>, PAN <IN_PAN_1>'   (names need the [ner] extra)
r.findings  # list[Finding]: entity, offsets, score
r.report  # counts by entity and category, never raw values
r.vault  # maps placeholders back to the originals

s.restore("Sure, I'll call <IN_PHONE_1> today.", r.vault)
# "Sure, I'll call +91 98765 43210 today."

Scrubber().mask("SSN 123-45-6789")  # 'SSN ***-**-6789': one-way, for logs (the dpdp profile above has no SSN)
```

### OpenAI and Anthropic

```python
# skip: needs an API key
from openai import OpenAI
from inkout import Scrubber
from inkout.integrations.openai import wrap

client = wrap(OpenAI(), scrubber=Scrubber(regions=["IN"]))
reply = client.chat.completions.create(model="gpt-5", messages=messages)  # redacted out, restored in
```

`inkout.integrations.anthropic.wrap` does the same for `messages.create` and the `messages.stream()` helper (`text_stream`, `get_final_message`), including `system` prompts and `tool_use` blocks. The OpenAI wrapper covers `chat.completions.create` and the Responses API (`responses.create`, with `input` and `instructions`). All of it works with `stream=True` and with async clients. Everything else on the client passes through untouched.

A new vault is made per request: because the full history is sent each turn, placeholders come out the same every turn. If the provider keeps the conversation for you (the Responses API's `previous_response_id`), earlier turns hold placeholders your new vault never saw, so share one vault: `wrap(client, scrubber, vault=Vault())`.

To redact message lists yourself (for RAG chunks, tool-call arguments, logs):

```python
messages = [
    {"role": "user", "content": "My SSN is 123-45-6789"},
    {
        "role": "assistant",
        "tool_calls": [
            {
                "id": "c1",
                "type": "function",
                "function": {"name": "lookup", "arguments": '{"email": "a@example.com"}'},
            }
        ],
    },
]
safe_messages, vault = s.redact_messages(messages)  # input untouched; JSON arguments stay valid JSON
```

### Streaming

```python
chunks = ["Your SSN is <US_", "SSN_1> and mail <EMAIL", "_ADDRESS_1>."]
r = s.redact("SSN 123-45-6789, mail a@example.com")
print("".join(s.restore_stream(chunks, r.vault)))  # Your SSN is 123-45-6789 and mail a@example.com.
```

A chunk that ends inside a possible placeholder is held back until the placeholder is complete or clearly is not one. Restoring also tolerates case changes, extra spaces and dropped brackets (`in_pan_1`, `[IN_PAN_1]`), and never restores a placeholder that is not in the vault.

### LiteLLM gateway

Run inkout as a guardrail in a LiteLLM proxy so every provider behind the gateway is covered. See [`examples/litellm`](examples/litellm): `python examples/litellm/demo.py` starts a fake provider and the real proxy, then shows what the provider received next to what the client got back.

### Vault, multi-turn and encryption

```python
from inkout import Vault

blob = r.vault.to_json()  # persist between turns
vault = Vault.from_json(blob)
s.redact("and also b@example.com", vault=vault)  # numbering continues

key = Vault.generate_key()  # needs inkout[crypt]
token = r.vault.to_json(key=key)  # encrypted: safe to store
Vault.from_json(token, key=key)
```

The vault holds the real values, so treat it like the data it came from. Encryption applies when you serialise it; in memory it is plain.

### Operators

`replace` (default), `mask` (keep the last four characters), `hash` (stable keyed hash, not reversible) and `drop`, per entity:

```python
Scrubber(operators={"CREDIT_CARD": "mask", "IP_ADDRESS": "hash", "*": "replace"})
```

### Tuning and observability

```python
from inkout import Scoring, Scrubber

s = Scrubber(
    threshold=0.5,  # redact at or above this score
    scoring=Scoring(validated=0.95, context=0.80, format_only=0.40, window=40),
    max_chars=2_000_000,  # refuse longer strings (None disables)
    on_report=lambda report: print(report.counts),  # counts only, never values
)
```

The `inkout` logger writes the same counts at DEBUG. Change the scores only with a benchmark in hand: `inkout bench` shows the effect.

### Command line

```bash
inkout scan file.txt --regions IN,US --format json   # entity, offsets and score only, never the values
inkout redact file.txt --vault-out vault.json        # vault written with mode 600
inkout restore reply.txt --vault vault.json
inkout bench --docs 2000                             # accuracy and speed
inkout coverage                                      # the table below
```

## Coverage

P0 entities ship in 0.1.0. "Context" means the match also needs a nearby keyword (for example "passport" or "PIN") to count, because the format alone is too common. Names and addresses come from an optional NER backend (see [Limitations](#limitations)).

<!-- coverage:start -->
| Region | Entity | Format | Validation | Priority |
| --- | --- | --- | --- | --- |
| Global | EMAIL_ADDRESS | RFC 5322 subset | Format | P0 |
| Global | CREDIT_CARD | 13–19 digits | Luhn + issuer prefix and length | P0 |
| Global | IBAN_CODE | Country code + 2 check digits + BBAN | Mod-97 + per-country length | P0 |
| Global | PHONE_NUMBER | E.164 and national formats | Country calling code and length (see US, India and EU rows) | P0 |
| Global | IP_ADDRESS | IPv4 / IPv6 | Parse | P0 |
| Global | API_KEY | Known prefixes (sk-, AKIA, ghp_ …) | Prefix + length | P1 |
| Global | DATE_OF_BIRTH | Dates | Context ("DOB", "born") | P1 |
| US | US_SSN | 3-2-4 digits | Reject area 000/666/900–999, group 00, serial 0000 | P0 |
| US | US_ITIN | 9XX-XX-XXXX | Valid group ranges | P0 |
| US | US_EIN | XX-XXXXXXX | Valid IRS prefix list | P0 |
| US | US_ROUTING | 9 digits | ABA 3-7-1 checksum | P0 |
| US | US_PHONE | NANP | Area/exchange rules | P0 |
| US | US_PASSPORT | 9 alphanumeric | Context | P1 |
| US | US_MBI | 11-char Medicare ID | Position rules | P1 |
| India | IN_AADHAAR | 12 digits, first digit 2–9 | Verhoeff | P0 |
| India | IN_AADHAAR_MASKED | XXXX XXXX 1234 | Format | P0 |
| India | IN_PAN | AAAAA9999A | 4th char = holder type | P0 |
| India | IN_UPI_ID | handle@psp | Known PSP handle list | P0 |
| India | IN_IFSC | AAAA0XXXXXX | Format + bank code list | P0 |
| India | IN_BANK_ACCOUNT | 9–18 digits | Context (IFSC nearby or "A/c") | P0 |
| India | IN_PHONE | +91 / 0 + 10 digits starting 6–9 | Format | P0 |
| India | IN_GSTIN | 15 chars | State code + embedded PAN + check char | P0 |
| India | IN_PIN_CODE | 6 digits | Context | P1 |
| India | IN_VOTER_ID | 3 letters + 7 digits | Context | P1 |
| India | IN_PASSPORT | Letter + 7 digits | Context | P1 |
| India | IN_ABHA | 14-digit health ID | Context | P1 |
| EU | EU_VAT | Country prefix + national format | Per-country checksum (DE, FR, NL, ES, IT, IE first) | P0 |
| Germany | DE_TAX_ID | 11 digits | ISO 7064 Mod 11,10 | P0 |
| France | FR_NIR | 15 digits (13 + key) | Key = 97 − (number mod 97) | P0 |
| Netherlands | NL_BSN | 9 digits | 11-proef | P0 |
| Portugal | PT_NIF | 9 digits | Mod-11 check digit | P0 |
| Poland | PL_PESEL | 11 digits (date of birth + serial + check) | Date and mod-10 check digit; context required | P0 |
| Spain | ES_DNI | 8 digits + letter | Mod-23 letter | P0 |
| Spain | ES_NIE | X-Y-Z + 7 digits + letter | Mod-23 letter | P0 |
| Italy | IT_FISCAL_CODE | 16 chars | Check character | P0 |
| Ireland | IE_PPSN | 7 digits + 1–2 letters | Weighted mod-23 | P0 |
| EU | PHONE_NUMBER | National formats (DE, FR, NL, ES, IT, IE) | Country rules; context except FR | P0 |
| UK | UK_NINO | AA999999A | Prefix rules | P1 |
| UK | UK_NHS | 10 digits | Mod-11 | P1 |
| Global | PERSON | Names, any script | NER extra only | P0 (extra) |
| Global | ADDRESS | Street addresses | NER extra | P1 (extra) |
<!-- coverage:end -->

How a candidate is scored: validated by checksum or rule is 0.95; format plus a context keyword within 40 characters (same line) is 0.80; format only is 0.40. The default threshold is 0.50, so format-only matches are visible with `inkout scan --debug` but not redacted. IDs whose checksum is weak (a single check digit, such as Aadhaar, SSN, ABA routing or NHS) drop to 0.45 when written as a bare run of digits with no context nearby. Separators (spaces, hyphens, dots, slashes) are accepted inside IDs, and Devanagari and other non-ASCII digits are normalised first.

Add a country: see [CONTRIBUTING.md](CONTRIBUTING.md) and the [`examples/country_pack`](examples/country_pack) template. Third parties can ship detectors through the `inkout.detectors` entry point without forking.

## Benchmark

The benchmark is part of the product, so read what it is before you read the numbers.

- **Synthetic.** `inkout/bench` generates labelled documents (support chats, KYC forms, call transcripts, emails, logs, JSON tool calls) in English, German, French, Spanish, Italian and Hinglish phrasing. Every ID is random and built to pass its public checksum. No real person's data is used.
- **Hard negatives.** About 15% of documents contain only look-alikes: order and invoice numbers, timestamps, epoch values, UUIDs, version strings, tracking numbers, SKUs, hashes and bare numbers.
- **Not independent.** The same people wrote the generator and the detectors, and some rules were added after seeing failures on the seed shown below. Seeds 101, 202 and 303 were never used for tuning and give similar results (P0 precision 0.998–0.999, recall 0.983–0.990, no hard-negative false positives). Real traffic will be messier. Treat these as a regression baseline, not as an accuracy guarantee.
- **Each region is scanned on its own.** A bare ten-digit number starting 6–9 is a valid Indian mobile and a valid US number, so enabling several regions together makes the earlier region in your list win. Documents with no personal data are scanned with every region on, the strictest setting.
- **Contiguous IDs without context are missed on purpose.** The recall gaps below are almost all bare 9–12 digit numbers (SSN, Aadhaar, German tax ID) with no keyword nearby. That is the price of not flagging order numbers.
- **Not measured yet:** names and addresses, a public PII dataset (such as ai4privacy) as a second reference, and any other tool on the same data.

<!-- bench:start -->
Synthetic benchmark: 2000 documents, seed 7.

| Entity | Tier | Precision | Recall | F1 | TP | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- |
| API_KEY | P1 | 1.000 | 1.000 | 1.000 | 49 | 0 | 0 |
| CREDIT_CARD | P0 | 0.986 | 1.000 | 0.993 | 137 | 2 | 0 |
| DATE_OF_BIRTH | P1 | 1.000 | 1.000 | 1.000 | 339 | 0 | 0 |
| DE_TAX_ID | P0 | 1.000 | 0.731 | 0.845 | 49 | 0 | 18 |
| EMAIL_ADDRESS | P0 | 1.000 | 1.000 | 1.000 | 520 | 0 | 0 |
| ES_DNI | P0 | 1.000 | 1.000 | 1.000 | 35 | 0 | 0 |
| ES_NIE | P0 | 1.000 | 1.000 | 1.000 | 35 | 0 | 0 |
| EU_VAT | P0 | 1.000 | 1.000 | 1.000 | 102 | 0 | 0 |
| FR_NIR | P0 | 1.000 | 1.000 | 1.000 | 26 | 0 | 0 |
| IBAN_CODE | P0 | 1.000 | 1.000 | 1.000 | 262 | 0 | 0 |
| IE_PPSN | P0 | 1.000 | 1.000 | 1.000 | 37 | 0 | 0 |
| IN_AADHAAR | P0 | 1.000 | 0.911 | 0.953 | 143 | 0 | 14 |
| IN_AADHAAR_MASKED | P0 | 1.000 | 1.000 | 1.000 | 50 | 0 | 0 |
| IN_ABHA | P1 | 1.000 | 0.978 | 0.989 | 44 | 0 | 1 |
| IN_BANK_ACCOUNT | P0 | 1.000 | 0.944 | 0.971 | 102 | 0 | 6 |
| IN_GSTIN | P0 | 1.000 | 1.000 | 1.000 | 44 | 0 | 0 |
| IN_IFSC | P0 | 1.000 | 1.000 | 1.000 | 108 | 0 | 0 |
| IN_PAN | P0 | 1.000 | 1.000 | 1.000 | 173 | 0 | 0 |
| IN_PASSPORT | P1 | 1.000 | 1.000 | 1.000 | 45 | 0 | 0 |
| IN_PHONE | P0 | 0.981 | 1.000 | 0.990 | 258 | 5 | 0 |
| IN_PIN_CODE | P1 | 1.000 | 1.000 | 1.000 | 52 | 0 | 0 |
| IN_UPI_ID | P0 | 1.000 | 1.000 | 1.000 | 137 | 0 | 0 |
| IN_VOTER_ID | P1 | 1.000 | 1.000 | 1.000 | 45 | 0 | 0 |
| IP_ADDRESS | P0 | 1.000 | 1.000 | 1.000 | 165 | 0 | 0 |
| IT_FISCAL_CODE | P0 | 1.000 | 1.000 | 1.000 | 35 | 0 | 0 |
| NL_BSN | P0 | 0.976 | 1.000 | 0.988 | 41 | 1 | 0 |
| PHONE_NUMBER | P0 | 1.000 | 1.000 | 1.000 | 464 | 0 | 0 |
| PL_PESEL | P0 | 1.000 | 1.000 | 1.000 | 38 | 0 | 0 |
| PT_NIF | P0 | 1.000 | 0.971 | 0.985 | 33 | 0 | 1 |
| UK_NHS | P1 | 1.000 | 1.000 | 1.000 | 416 | 0 | 0 |
| UK_NINO | P1 | 1.000 | 1.000 | 1.000 | 216 | 0 | 0 |
| US_EIN | P0 | 1.000 | 1.000 | 1.000 | 45 | 0 | 0 |
| US_ITIN | P0 | 1.000 | 1.000 | 1.000 | 48 | 0 | 0 |
| US_MBI | P1 | 1.000 | 1.000 | 1.000 | 49 | 0 | 0 |
| US_PHONE | P0 | 1.000 | 1.000 | 1.000 | 119 | 0 | 0 |
| US_ROUTING | P0 | 1.000 | 1.000 | 1.000 | 45 | 0 | 0 |
| US_SSN | P0 | 1.000 | 0.947 | 0.973 | 161 | 0 | 9 |

| Metric | Result | Target |
| --- | --- | --- |
| Precision, P0 entities (micro) | 0.998 | ≥ 0.98 |
| Recall, P0 entities (micro) | 0.986 | ≥ 0.95 |
| False positives on hard negatives | 0.00% (0 of 2183) | ≤ 1% |
<!-- bench:end -->

Speed (Apple M2, Python 3.13, core only, no NER): about 0.2 ms for 2 KB of ordinary prose, and about 4.3 ms for the benchmark's 2 KB documents, which are unusually dense (around 48 findings each). Import takes about 40 ms. Run `inkout bench` to measure your own machine.

## Profiles

```python
Scrubber(regions=["IN"], profile="dpdp")  # Indian identifiers plus the global ones
Scrubber(regions=["EU"], profile="gdpr")  # EU and UK identifiers plus the global ones
Scrubber(regions=["US"], profile="hipaa")  # the HIPAA Safe Harbor identifiers inkout can detect
```

A profile restricts the entity set and tags each finding in `report.categories` (for example "National identification number (Art. 87)" under `gdpr`, "Social Security numbers" under `hipaa`). The tags help you triage. They are not a legal determination.

## Limitations

- **Detection is never 100%.** inkout will miss some personal data and will occasionally flag something that is not. It does not make an application compliant with DPDP, GDPR, HIPAA or anything else. Do not use it as the only control around sensitive data.
- **Text only.** No images, PDFs or audio.
- **Names and addresses need a model, and Indic-script names are not solved.** The core finds structured identifiers. `ner=True` loads `urchade/gliner_multi_pii-v1` (tagged Apache-2.0 on Hugging Face) through `inkout[ner]`. On 480 synthetic sentences it found Latin-script names in English, German, French, Spanish, Italian and Hinglish (60 of 60 in each) but **found none of 60 Devanagari names**, and it costs about 75 ms per sentence on a laptop CPU. Presidio's spaCy model did worse on the same sentences (see [docs/comparison.md](docs/comparison.md)) and also found none of the Devanagari names. You can pass any object with an `extract(text)` method instead.
- **Bare IDs need context.** A bare run of digits that only a single check digit supports (Aadhaar, SSN, ABA routing, NHS, German tax ID, BSN) is not redacted unless it is grouped or a keyword is nearby. Keywords are English, romanised Hindi, German, French, Dutch, Spanish and Italian.
- **Accuracy on data we did not write is lower than on our own benchmark.** On two public Apache-2.0 datasets (2,100 documents) inkout found 65.5% of labelled spans at 74.4% precision; most misses are labelled values that fail their own checksum. See [docs/public-eval.md](docs/public-eval.md). Only three validators (UK NINO, US EIN, US SSN) have been checked against the issuer's own page; the rest agree with python-stdnum ([docs/verification.md](docs/verification.md)).
- **Aadhaar numbers come back masked.** `restore` returns `XXXX XXXX 1234` and `vault.to_json()` writes the masked form, unless you opt in with `reveal=("IN_AADHAAR",)` or `allow_full_aadhaar=True`. The vault still holds the full number in memory while it lives.
- **Restore returns the first spelling.** Two spellings of one value share a placeholder, so `restore` returns the first one it saw (`98765 43210` and `+91 9876543210` both come back as whichever appeared first).
- **Models may rewrite or drop placeholders.** inkout restores common variants, but a model can drop or rename one. In an informal hand test on one model (ChatGPT, five prompts: rewrite, summarise, translate, JSON extraction, table), the placeholders came back unchanged in the four tasks that needed the values, and were left out of the summary, which did not need them; nothing was renamed or invented. That is five prompts on one model, not a failure rate, and OpenAI, Anthropic, Gemini and Llama models have not been measured at scale. The placeholder template is configurable.
- **Streaming helpers are partly wrapped.** `messages.stream()` yields the raw stream events (the SDK's extra helper events such as `text` and `input_json` are dropped) and exposes `text_stream`, `get_final_text` and `get_final_message`; other attributes pass through unrestored. Calls the wrappers do not know (embeddings, batches, `with_options`) are untouched.
- **Text that already looks like a placeholder is safe.** If the input contains `<EMAIL_ADDRESS_1>`, inkout reserves that exact placeholder and numbers real values around it, so restore never turns the user's literal text into someone's email address.
- **The vault is sensitive.** It holds the real values. It lives in memory (or wherever you serialise it), and `to_json(key=...)` encrypts it at rest.
- **Hash is not anonymisation.** `hash` is a keyed hash of a low-entropy value; a determined party who can guess candidates can recover it.
- **Concurrency.** A `Scrubber` is read-only after it is built and can be shared by threads and asyncio tasks. A `Vault` is lock-protected but belongs to one conversation.
- **Oversized input is refused, not skipped.** Strings over `max_chars` (default 2,000,000) raise `InputTooLarge`, so a huge payload can never pass through unredacted. Pass `str`, not `bytes`: other types raise `TypeError`.
- **No network calls and no logging of raw values.** The core makes no network calls (the optional `ner` extra downloads a model from Hugging Face the first time it loads), output is deterministic for the same input and config, and debug output shows entity types and offsets only.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check . && mypy && pytest
python scripts/update_readme.py     # refresh the generated tables
```

Tests cover every validator against published vectors and against [python-stdnum](https://arthurdejong.org/python-stdnum/) as an independent implementation, a round-trip property (`restore(redact(x)) == x`) on 10,000 generated documents, streaming at every chunk size, golden message formats, the real OpenAI and Anthropic SDK clients against a local server, the LiteLLM guardrail, and a ReDoS check on every regex.

## Beyond the library

inkout covers detection and restore. It does not decide which regions and profiles fit your data, where the vault and logs live, or what your models do with placeholders. If you want a second pair of eyes on a PII rollout, [Dwayo AI](https://dwayo.ai/engineering-resources/inkout/) offers a fixed-scope PII-safe LLM rollout review for one workflow. [Book a call](https://meetings-na2.hubspot.com/devji/ai-discovery).

## License

Apache-2.0. See [LICENSE](LICENSE).
