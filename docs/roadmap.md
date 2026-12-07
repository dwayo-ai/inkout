# Roadmap

These are intentions, not commitments. Dates are not promised.

## 0.1 (this release)

Dependency-free core, 36 entities across US, EU, India and the UK, reversible vault with optional encryption, OpenAI and Anthropic wrappers, LiteLLM guardrail, optional GLiNER names, a synthetic benchmark, and the comparisons in [comparison.md](comparison.md) and [public-eval.md](public-eval.md).

## Next

- **Measure placeholder survival properly.** A hand test on one model showed placeholders kept in four of five tasks. A scripted run across several models and a few hundred prompts would give a real rate.
- **Close the verification gaps** listed in [verification.md](verification.md) by reading each issuer's specification and adding a test.
- **More country packs.** The 21 EU countries in [good-first-issues.md](good-first-issues.md) are written up as starter issues.
- **Recall on bare IDs.** German tax ID, Aadhaar and SSN with no context word are the weakest structured families in the benchmark.

- **Aadhaar Virtual IDs.** Detect the 16-digit VID. Needs a confirmed format source first.
- **Aadhaar reference-key vault.** A vault backend that stores a user's Aadhaar Data Vault reference key instead of the number.

## Later

- Framework examples (LangChain) and a notebook demo.
- Better handling when the provider keeps conversation state.
- Text in images and PDFs is out of scope for now and would be a separate project.

## Not planned

- **Names in Devanagari and other Indic scripts.** Neither GLiNER nor spaCy found any in our test, and our users do not need it. Latin-script names, including Hindi written in Latin letters, work with the `ner` extra. Contributions welcome; any object with an `extract(text)` method can be plugged in.

- Anything that sends your data to a service for detection. The core stays offline.
- Claims of legal compliance.
