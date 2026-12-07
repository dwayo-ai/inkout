# Security policy

inkout handles personal data, so we treat bugs in it seriously.

## What counts as a security issue

- Personal data **leaking**: a value that should have been redacted reaching a log, a report, an exception message, or the network because of a bug (as opposed to a detection miss, see below).
- Raw values appearing in `Report`, `repr`, debug output or CLI `scan` output.
- A full Aadhaar number restored or saved without the caller opting in (`reveal`, `allow_full_aadhaar`).
- Vault encryption or serialisation flaws.
- Regular expressions that can be made to hang (ReDoS) on attacker-controlled text.
- Restoring a placeholder that was not issued by the vault.

## What does not

- **Detection misses.** inkout is not a guarantee: a missed ID or a name the model did not find is a bug report, not a vulnerability. Please open a public issue with a synthetic example.
- Anything that needs control of the process memory or the vault file.

## Reporting

Use GitHub's **private vulnerability reporting** on this repository (Security tab, "Report a vulnerability"). Do not open a public issue or pull request for a vulnerability. If you cannot use GitHub, email dev@dwayo.ai instead, with "inkout security" in the subject. Please include a minimal synthetic input that reproduces it, never real personal data.

We aim to acknowledge reports within 5 working days and to ship a fix or a mitigation for confirmed issues as quickly as we can, crediting reporters who want credit.

## Supported versions

Only the latest release receives fixes while the project is pre-1.0.
