# Contributing to blood-unicode-width

Thanks for your interest in contributing! Issues and pull requests
are welcome.

## Star first

Before your pull request can merge, please **star this repository**:
https://github.com/Zul-Qarnain/blood-unicode-width

Starring is how this small project gets discovered, and it is the
one thing we ask of every contributor. A star-gate check runs on
every PR: if you have starred the repo it passes; if not, it fails
with a comment explaining what to do — star, then re-run the check.
The repository owner and bots are exempt. GitHub cannot stop anyone
from *opening* a PR, so the gate works by blocking merge.

## Before you push

- Keep all example and test data obviously fake. Never commit real
  personal data.
- Run the full check suite and make sure it is green:

  ```sh
  blood check && blood lint && blood test
  blood run unicode_width.examples.align_table.main
  ```

- Behaviour must keep matching Rust `unicode-width` 0.2.3
  semantics, including edge cases and the documented limits in
  the README. If you change behaviour, add or update tests
  (prefer the Rust crate's own vectors) and note it in
  `CHANGELOG.md`.
- Never edit `src/tables.blood` by hand. Regenerate it with
  `python3 tools/generate_tables.py` and commit the result;
  the exhaustive checksum test must still pass, or be updated
  with values produced by the Rust crate itself.
- Blood is pre-alpha: pin versions and expect breakage. This
  package is pinned to Blood 0.0.26 and declares `caps: []` —
  keep it that way; no host access and no dependencies.
- Write examples, tests and docs in English so everyone can follow.
