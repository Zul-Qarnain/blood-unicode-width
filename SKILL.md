---
name: blood-unicode-width
description: Displayed column width of Unicode text in Blood — unicode_width.str_width / str_width_cjk for strings, char_width / char_width_cjk for one codepoint (Option, None for controls), codepoints_width for codepoint vectors, pad_end/pad_start by displayed width, unicode_version. Use when a Blood program aligns terminal tables, pads mixed English/Bangla/CJK/emoji text, truncates by columns, or needs East Asian wide, combining-mark, emoji-sequence or ambiguous-CJK width rules.
---

# blood-unicode-width

Package `unicode_width` (repo `Zul-Qarnain/blood-unicode-width`),
pinned to Blood 0.0.26. Pure Blood, `caps: []`, no dependencies.
Port of Rust unicode-width 0.2.3 semantics and tables
(Unicode 18.0.0).

## Install

```sh
blood pkg add github:Zul-Qarnain/blood-unicode-width@v0.1.1 --name unicode_width
blood pkg lock
```

No caps or grants lines needed.

## API

```blood
unicode_width.str_width("hello")        // 5
unicode_width.str_width("你好")          // 4
unicode_width.str_width("ঢাকা")          // 2
unicode_width.str_width("👩‍🔬")          // 2, ZWJ sequence
unicode_width.str_width("🇧🇩")           // 2, flag
unicode_width.str_width("·")            // 1, ambiguous non-CJK
unicode_width.str_width_cjk("·")        // 2, ambiguous CJK

unicode_width.char_width(0x4F60)        // .Some(2)
unicode_width.char_width(0x0301)        // .Some(0)
unicode_width.char_width(0x000A)        // .None, control
unicode_width.char_width_cjk(0x00B7)    // .Some(2)
unicode_width.unicode_version()         // (18, 0, 0)
unicode_width.codepoints_width([0x4F60, 0x597D])  // 4, char_iter_width
unicode_width.pad_end("ঢাকা", 6)          // "ঢাকা    ", pad by width
unicode_width.pad_start("42", 5)        // "   42"
```

## Rules an agent must not get wrong

- Pad and truncate by `str_width`, never by byte length,
  `str.len()` (bytes) or codepoint count: combining marks are
  0, East Asian wide/fullwidth are 2, emoji ZWJ/flag/keycap/
  modifier/tag sequences total 2.
- Single characters are codepoints (`u64`), not strings:
  `char_width(0x61)`, not `char_width("a")`. Controls return
  `.None`; surrogates and values above U+10FFFF also `.None`.
- Inside a string, controls count 1 each except `"\r\n"` = 1
  total and `"\n"` = 1. Line-break first, then measure.
- Use the `_cjk` variants only for East Asian contexts:
  ambiguous characters (·, “ ”, subscripts) become 2 there,
  and text-presentation sequences stay 2 instead of dropping
  to 1.
- Width is a column estimate, not rendering: some Bangla and
  other Brahmic conjuncts shape differently in real fonts
  (e.g. `str_width("কি")` is 2). Do not promise pixel-exact
  alignment for complex scripts.
- This package does not segment graphemes and does not
  normalize text; width only.
- Example/test data must be clearly fake. Docs and examples in
  English.
