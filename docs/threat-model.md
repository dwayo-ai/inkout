# Threat model

inkout sits between your application and an LLM provider. It replaces personal data with placeholders before a request leaves, and puts the real values back in the reply. This page says what it is meant to protect, from whom, and where it stops.

## What it protects

The real values of the personal data it detects (emails, card numbers, national IDs and so on) in text sent to a model provider, including tool-call arguments and system prompts.

## Who it defends against

| Adversary | What they can see | What inkout does |
| --- | --- | --- |
| The model provider, or anyone reading its logs, traces or training data | Everything in the request and the reply | Detected values never leave your process. They see `<EMAIL_ADDRESS_1>`. |
| A third party who writes text into your prompt (a web page, an email, a document) | They can try to make a reply contain placeholders that expand into someone else's data | Look-alikes already in the input are reserved, so restore never turns text the user wrote into a real value. Unknown placeholders are never restored. |
| A reader of your application logs | Whatever your app logs | The core makes no network calls, and its debug output shows entity types and offsets, never raw values. |
| Someone who gets the saved vault | The mapping from placeholders to real values | `to_json(key=...)` encrypts it with Fernet (`inkout[crypt]`). An unencrypted vault is as sensitive as the data. |

## What it does not do

- **It misses data.** Detection is never complete. A number with a bad checksum, an unlabeled bare ID, a name when the NER extra is off, or text in a script the models do not cover goes through unchanged. Do not use inkout as the only control.
- **It does not hide what the text is about.** Replacing a name with `<PERSON_1>` leaves the rest of a sentence, which can identify someone on its own.
- **Placeholders are consistent within a vault.** The provider can see that two mentions are the same value. Across requests with separate vaults they cannot link them.
- **The model can drop or change placeholders.** Then the reply simply lacks that value. Nothing is invented, but the user may not get what they expected.
- **Hashing is not anonymisation.** The `hash` operator is a keyed hash of a low-entropy value. Someone who can guess candidates can recover it.
- **Not covered:** images, PDFs, audio, files, embeddings of raw text, and anything a wrapper does not wrap (unknown SDK calls pass through untouched).
- **Compliance.** inkout does not make an application compliant with DPDP, GDPR, HIPAA or anything else.
- **Aadhaar is masked on the way out by default.** `restore` returns `XXXX XXXX 1234` and `to_json` writes the masked form unless the caller opts in. The vault still holds the full number in memory while it lives, and Python cannot reliably wipe strings. Indian law restricts how full Aadhaar numbers may be stored and displayed, and inkout does not make an application compliant with it.
- **Memory.** The vault lives in process memory. A memory dump or a crash report that includes it exposes the values.

## Failure behaviour

Oversized input raises `InputTooLarge` rather than passing through unredacted. Non-string input raises `TypeError`. A detector plugin that fails to load raises a Python warning and is left out, so redaction continues without it. Check your warnings if you rely on a plugin.

## Reporting a problem

See [SECURITY.md](../SECURITY.md).
