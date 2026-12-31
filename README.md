# blood-unicode-width

[![CI](https://github.com/Zul-Qarnain/blood-unicode-width/actions/workflows/ci.yml/badge.svg)](https://github.com/Zul-Qarnain/blood-unicode-width/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Blood 0.0.26](https://img.shields.io/badge/Blood-0.0.26-red.svg)](https://github.com/anomalyco/blood)
[![Tests](https://img.shields.io/badge/tests-30%20offline-brightgreen.svg)](#develop)
[![BloodPkg](https://bloodpkg.org/badge/zul-qarnain/blood-unicode-width.svg)](https://bloodpkg.org/pkg/zul-qarnain/blood-unicode-width/)

**Displayed width of Unicode text for
[Blood](https://github.com/anomalyco/blood)** — how many terminal
columns a character or string occupies, ported from the Rust
[`unicode-width`](https://crates.io/crates/unicode-width) crate
(0.2.3, Unicode 18.0.0) with the same rules and test vectors.

Pure Blood, `caps: []` — no filesystem, network, clock or
randomness, and no dependencies.

> **Pre-alpha warning:** Blood itself is early pre-alpha with no
> backward compatibility before 1.0. This package is pinned to
> Blood **0.0.26**.

## Install

```sh
blood pkg add github:Zul-Qarnain/blood-unicode-width@v0.1.1 --name unicode_width
blood pkg lock
```

Or from the [blood.supply registry](https://blood.supply/registry/#/zul-qarnain/unicode_width):

```sh
blood pkg add zul-qarnain/unicode_width
blood pkg lock
```

No caps or grants lines are needed: this package asks for nothing.

## Quick start

```blood
unicode_width.str_width("hello")        // 5
unicode_width.str_width("你好")          // 4, East Asian wide
unicode_width.str_width("ঢাকা")          // 2, Bangla vowel sign is zero-width
unicode_width.str_width("👩‍🔬")          // 2, emoji ZWJ sequence
unicode_width.str_width("🇧🇩")           // 2, regional-indicator flag
unicode_width.str_width("1️⃣")            // 2, keycap sequence
unicode_width.str_width("·")            // 1, ambiguous in non-CJK
unicode_width.str_width_cjk("·")        // 2, ambiguous in CJK

unicode_width.char_width(0x4F60)        // .Some(2)
unicode_width.char_width(0x0301)        // .Some(0), combining mark
unicode_width.char_width(0x000A)        // .None, control character
unicode_width.char_width_cjk(0x00B7)    // .Some(2)
unicode_width.unicode_version()         // (18, 0, 0)
```

Pad by displayed width, not bytes or codepoints, to align mixed
English/Bangla/CJK/emoji tables. Run the full example (all data
fake):

```sh
blood run unicode_width.examples.align_table.main
```

## API

| Item | Rust equivalent | Notes |
|------|-----------------|-------|
| `unicode_width.str_width(s)` | `UnicodeWidthStr::width` | Ambiguous = 1 column |
| `unicode_width.str_width_cjk(s)` | `UnicodeWidthStr::width_cjk` | Ambiguous = 2 columns |
| `unicode_width.char_width(cp)` | `UnicodeWidthChar::width` | `Option<u64>`; `.None` for controls |
| `unicode_width.char_width_cjk(cp)` | `UnicodeWidthChar::width_cjk` | CJK ambiguous handling |
| `unicode_width.codepoints_width(cps)` | `char_iter_width` | Width of a `Vec<u64>` of codepoints; non-scalars count 1 |
| `unicode_width.codepoints_width_cjk(cps)` | `char_iter_width_cjk` | CJK variant |
| `unicode_width.pad_end(s, columns)` / `pad_start(s, columns)` | — (Blood addition) | Space-pad to `columns` by displayed width; never truncates |
| `unicode_width.pad_end_cjk` / `pad_start_cjk` | — (Blood addition) | Pad measuring with `str_width_cjk` |
| `unicode_width.unicode_version()` | `UNICODE_VERSION` | `(18, 0, 0)` |

Single characters are passed as codepoints (`u64`), since this
API surface has no Blood char type. A codepoint that is not a
Unicode scalar value (a surrogate, or above U+10FFFF) returns
`.None`; Rust's `char` type makes that question unaskable.

Rust's `char_iter_width` / `char_iter_width_cjk` iterator helpers
are `codepoints_width` / `codepoints_width_cjk` here, taking a
`Vec<u64>` of codepoints and applying the same sequence rules
as `str_width`. A non-scalar codepoint in the vector counts as
1 column, like a control character inside a string.

`pad_end` / `pad_start` (and their `_cjk` variants) are Blood
additions with no Rust equivalent, for the table-alignment use
case in the example: they space-pad to a column count measured
by displayed width and never truncate.

## Rules

String width is not always the sum of character widths. Exactly
as in Rust unicode-width 0.2.3:

- East Asian Wide/Fullwidth characters are 2 columns; combining
  marks, default-ignorable characters, Hangul vowel/trailing
  jamo and most format characters are 0; the soft hyphen
  U+00AD is 0; U+17D8 is 3; almost everything else is 1.
- Ambiguous-width characters are 1 column normally and 2 in
  the `_cjk` variants, except letters and modifier symbols,
  which stay 1 in both.
- Emoji ZWJ sequences, modifier sequences (👍🏽), presentation
  sequences (☀️), flags (🇧🇩), keycaps (1️⃣) and tag sequences
  (subdivision flags) are 2 columns in total. Text presentation
  sequences (♈︎) are 1 column outside CJK contexts.
- Script ligatures collapse: Arabic Lam-Alef, Hebrew
  Alef-ZWJ-Lamed, Buginese, Khmer coeng, Lisu tone letters,
  Old Turkic and Tifinagh bi-consonants, plus Kirat Rai
  canonical equivalences. Canonically equivalent strings get
  the same width.
- Control characters have no single-character width (`.None`),
  but inside a string each counts 1 column, except that
  `"\r\n"` counts 1 in total and `"\n"` counts 1. Feed
  line-segmented text if you are doing line breaking.
- Quotes U+2018/U+2019/U+201C/U+201D change width with
  variation selectors U+FE00–U+FE02, and `<`, `=`, `>` widen
  under U+0338 in CJK contexts.

## Honest limits

- **Rendering is font-dependent.** Like the Rust crate, this is
  a column estimate. Complex Brahmic shaping (including some
  Bangla conjuncts and pre-base vowel signs), defective
  combining sequences and nonstandard jamo sequences can render
  with a different width than computed here. For example
  `str_width("কি")` is 2 because ি counts 1, although it
  renders as one cluster.
- **Tables are Unicode 18.0.0**, matching unicode-width 0.2.3.
  `src/tables.blood` is generated by
  `tools/generate_tables.py`, which extracts per-codepoint
  width/state data from that crate and compresses it into
  ranges; rerun it to update, never edit the tables by hand.
- **No grapheme segmentation.** This measures width only; it
  does not split text into grapheme clusters (that is the
  separate `unicode-segmentation` port in this series), and it
  does not normalize text (see the existing `nfd` package).
- Lookup is a binary search over generated ranges, not the
  Rust crate's multi-level trie. Results are identical
  (verified exhaustively, below); very hot loops pay a few
  extra comparisons per character.

## Verification

Beyond the ported test vectors, this port was verified against
the Rust crate itself before release:

- **Every scalar value:** a checksum over `char_width` and
  `char_width_cjk` for all 1,112,064 Unicode scalar values
  matches the Rust crate exactly (this checksum is also a
  shipped regression test).
- **Sequence fuzz:** 20,000 deterministic pseudo-random strings
  over a 55-character alphabet of sequence-forming characters
  (ZWJ, variation selectors, regional indicators, tags,
  ligature parts, controls) give identical total `str_width`
  and `str_width_cjk` in Blood and Rust.

## Attribution

Behaviour, width/state tables and test vectors are ported from
the Rust [unicode-width](https://github.com/unicode-rs/unicode-width)
crate, version 0.2.3, by the Rust Project Developers and
contributors, licensed MIT OR Apache-2.0. The Blood
implementation and its table format are independent; see
[LICENSE](LICENSE) and [NOTICE](NOTICE).

Part of the **Rust to Blood** series: porting well-known Rust
crates to Blood, one by one, only where nobody else has made
them yet.

## Develop

```sh
blood check
blood lint
blood test
blood run unicode_width.examples.align_table.main
```

30 offline tests: the Rust crate's own vectors plus Bangla,
emoji-sequence and edge cases, including the exhaustive
scalar-value checksum.

## Contributing

Issues and pull requests are welcome — see
[CONTRIBUTING.md](CONTRIBUTING.md). Starring the repository is
appreciated and helps discovery, but nothing blocks merging
on it.

## License

MIT — see [LICENSE](LICENSE).
