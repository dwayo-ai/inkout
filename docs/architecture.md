# Architecture

The core is plain Python with no third-party dependencies. Everything else (OpenAI, Anthropic, LiteLLM, Presidio, GLiNER, encryption) is an optional extra.

## The pipeline

```
text
 -> extract     walk messages / JSON, pick out the strings to scan
 -> normalise   NFKC, non-ASCII digits to ASCII, dash and zero-width handling; keeps an offset map
 -> detect      regex candidates, then a validator (checksum or rule) for each
 -> resolve     choose between overlapping candidates
 -> transform   replace, mask, hash or drop
 -> vault       remember placeholder <-> original value
 -> rebuild     put the redacted strings back into the original structure
 ...model call...
 -> restore     swap placeholders in the reply back to the real values
```

## Detection and scoring

Each detector finds candidates with a regex and checks them with a validator. A candidate gets a score: **0.95** if the value validates, **0.80** if a context word is near it, **0.40** for format only. The threshold is **0.5**, so a bare value with no checksum and no context word is not redacted. Context words are looked up on the same line within 40 characters, in seven languages. IDs with a weak checksum (one check digit) score 0.45 when bare, so they need a context word or a grouped format.

Hard-negative rules run before scoring: a label such as "order no." or "reference" always overrides context, and timestamps, UUIDs, version strings and epoch values are rejected unless context says otherwise.

## Resolution

When candidates overlap, the longest span wins, then validated over unvalidated, then detector priority. NER hits rank below all structured hits.

## Vault and restore

The same canonical value always gets the same placeholder in a vault, and the first spelling seen is what restore returns. The vault is lock-protected and exports to JSON, optionally Fernet-encrypted. Placeholders that already appear in the input are reserved so they cannot be spoofed.

Restore matches placeholders tolerantly (case, brackets, spacing, a dropped bracket) and never restores a placeholder it does not know. `StreamRestorer` holds back a partial placeholder across chunks. Tool-call arguments are restored with JSON escaping.

## Layout

| Path | Role |
| --- | --- |
| `src/inkout/scrubber.py` | The public API (`Scrubber`) and the orchestration above |
| `src/inkout/detectors/` | 38 detectors by region (`global_`, `us`, `india`, `eu`), `negatives.py` for hard negatives |
| `src/inkout/validators.py` | Checksums and rules, plus helpers the benchmark uses to build valid values |
| `src/inkout/normalise.py`, `context.py` | Text normalisation with offset map; context keywords |
| `src/inkout/vault.py`, `restore.py` | Placeholder store; restore and streaming restore |
| `src/inkout/formats.py` | Message and JSON walkers |
| `src/inkout/integrations/` | OpenAI (chat and Responses), Anthropic, LiteLLM guardrail, Presidio export |
| `src/inkout/ner/` | Optional NER interface and GLiNER backend |
| `src/inkout/bench/` | Synthetic benchmark generator and runner |
| `scripts/` | README generation, comparisons, public-dataset evaluation |

## Extending

Third-party country packs register through the `inkout.detectors` entry point (see `examples/country_pack/`). A name or address backend is any object with an `extract(text)` method.
