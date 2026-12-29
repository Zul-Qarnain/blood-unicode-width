#!/usr/bin/env python3
"""Regenerate src/tables.blood from the Rust unicode-width crate.

The width/state tables in this package are derived from the
unicode-width 0.2.3 crate's own generated tables (Unicode 18.0.0),
which are licensed MIT OR Apache-2.0; see ../NOTICE. This script:

1. Downloads the unicode-width 0.2.3 .crate file from crates.io
   (or uses --crate-dir for an already-extracted copy).
2. Copies its src/ into a scratch Cargo project and patches only
   module visibility, so a small extractor binary can read the
   crate's internal per-codepoint (width, state) lookup and its
   property predicates for every Unicode scalar value.
3. Compresses those results into contiguous ranges and writes
   src/tables.blood.

Requires: python3, cargo/rustc on PATH (or ~/.cargo/bin), network
access unless --crate-dir is given. Run from the package root:

    python3 tools/generate_tables.py
    python3 tools/generate_tables.py --crate-dir /path/to/unicode-width-0.2.3
    python3 tools/generate_tables.py --check   # fail if tables.blood is stale

Rows extracted from the crate are validated (every scalar value
exactly once, widths 0..3, 16-bit state codes, known flag bits)
before anything is written, and the output is written atomically,
so a bad extraction can never leave a half-written tables.blood.
"""

import argparse
import io
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request

CRATE_VERSION = "0.2.3"
CRATE_URL = f"https://crates.io/api/v1/crates/unicode-width/{CRATE_VERSION}/download"

EXTRACT_RS = """
use uw_extract::lookup::{lookup_width, lookup_width_cjk};
use uw_extract::props::*;
fn main() {
    for cp in 0u32..=0x10FFFF {
        let Some(c) = char::from_u32(cp) else { continue };
        let (w, info) = lookup_width(c);
        let (wc, infoc) = lookup_width_cjk(c);
        let mut flags = 0u32;
        if is_joining_group_lam(c) { flags |= 1; }
        if is_ligature_transparent(c) { flags |= 2; }
        if starts_emoji_presentation_seq(c) { flags |= 4; }
        if starts_non_ideographic_text_presentation_seq(c) { flags |= 8; }
        if is_emoji_modifier_base(c) { flags |= 16; }
        if is_transparent_zero_width(c) { flags |= 32; }
        if is_solidus_transparent(c) { flags |= 64; }
        println!("{cp} {w} {} {wc} {} {flags}", info.0, infoc.0);
    }
}
"""

CARGO_TOML = """
[package]
name = "uw-extract"
version = "0.0.0"
edition = "2021"

[lib]
name = "uw_extract"
path = "src/lib.rs"

[features]
default = ["cjk"]
cjk = []

[dependencies]
"""

FLAG_TABLES = [
    (0, "LAM_RANGES", "Joining_Group=Lam (Arabic Lam-Alef ligature)"),
    (1, "LIGATURE_TRANSPARENT_RANGES", "default-ignorable combining marks and ZWJ"),
    (2, "EMOJI_PRESENTATION_SEQ_RANGES", "bases of emoji presentation sequences (base + U+FE0F)"),
    (3, "TEXT_PRESENTATION_SEQ_RANGES", "non-ideographic bases of text presentation sequences (base + U+FE0E)"),
    (4, "EMOJI_MODIFIER_BASE_RANGES", "Emoji_Modifier_Base"),
    (5, "TRANSPARENT_ZERO_WIDTH_RANGES", "zero-width Joining_Type=Transparent"),
    (6, "SOLIDUS_TRANSPARENT_RANGES", "transparent to U+0338 solidus overlay (CJK)"),
]


def patch_crate(src: pathlib.Path, dst: pathlib.Path) -> None:
    shutil.copytree(src, dst)
    lib = dst / "lib.rs"
    text = lib.read_text()
    text = text.replace("#![deny(missing_docs)]", "")
    text = text.replace("mod lookup;", "pub mod lookup;")
    text = text.replace("mod props;", "pub mod props;")
    text = text.replace("mod width_info;", "pub mod width_info;")
    lib.write_text(text)

    wi = dst / "width_info.rs"
    text = wi.read_text()
    text = text.replace("pub(crate) struct WidthInfo(u16);", "pub struct WidthInfo(pub u16);")
    text = text.replace("pub(crate) fn", "pub fn")
    wi.write_text(text)

    gen_wi = dst / "gen" / "width_info.rs"
    gen_wi.write_text(gen_wi.read_text().replace("pub(crate) const", "pub const"))

    lookup = dst / "lookup.rs"
    text = lookup.read_text()
    text = text.replace("pub(crate) use gen::lookup_width;", "pub use gen::lookup_width;")
    text = text.replace("pub(crate) use gen::lookup_width_cjk;", "pub use gen::lookup_width_cjk;")
    lookup.write_text(text)

    gen_lookup = dst / "gen" / "lookup.rs"
    gen_lookup.write_text(gen_lookup.read_text().replace("pub(crate) fn", "pub fn"))

    props = dst / "props.rs"
    props.write_text(props.read_text().replace("pub(crate) fn", "pub fn"))


def extract_rows(crate_dir: pathlib.Path) -> list[list[int]]:
    cargo = shutil.which("cargo") or str(pathlib.Path.home() / ".cargo" / "bin" / "cargo")
    with tempfile.TemporaryDirectory(prefix="uw-extract-") as tmp:
        root = pathlib.Path(tmp)
        patch_crate(crate_dir / "src", root / "src")
        (root / "Cargo.toml").write_text(CARGO_TOML)
        (root / "src" / "bin").mkdir()
        (root / "src" / "bin" / "extract.rs").write_text(EXTRACT_RS)
        out = subprocess.run(
            [cargo, "run", "--release", "--quiet", "--bin", "extract"],
            cwd=root, capture_output=True, text=True, check=True,
        )
    return [[int(x) for x in line.split()] for line in out.stdout.splitlines()]


def validate_rows(rows):
    """Reject a malformed extraction before it can be written.

    Every Unicode scalar value must appear exactly once, in
    order; widths must fit the 2-bit packing in tables.blood,
    state codes the 16-bit fields, and flags the known bits.
    Raises ValueError with the first problem found.
    """
    expected = [cp for cp in range(0x110000)
                if not 0xD800 <= cp <= 0xDFFF]
    if len(rows) != len(expected):
        raise ValueError(
            f"unexpected row count {len(rows)}, want {len(expected)}")
    for row, cp in zip(rows, expected):
        if len(row) != 6:
            raise ValueError(f"U+{cp:04X}: want 6 fields, got {row!r}")
        got, width, state, width_cjk, state_cjk, flags = row
        if got != cp:
            raise ValueError(f"row out of order: got U+{got:04X}, "
                             f"want U+{cp:04X}")
        if not 0 <= width <= 3 or not 0 <= width_cjk <= 3:
            raise ValueError(f"U+{cp:04X}: width out of range {row!r}")
        if not 0 <= state <= 0xFFFF or not 0 <= state_cjk <= 0xFFFF:
            raise ValueError(f"U+{cp:04X}: state out of range {row!r}")
        if flags & ~0x7F:
            raise ValueError(f"U+{cp:04X}: unknown flag bits {row!r}")


def width_ranges(rows):
    """Contiguous ranges of (width, info, width_cjk, info_cjk)."""
    ranges = []
    start = prev = rows[0][0]
    cur = tuple(rows[0][1:5])
    for row in rows[1:]:
        if row[0] == prev + 1 and tuple(row[1:5]) == cur:
            prev = row[0]
        else:
            ranges.append((start, prev, cur))
            start = prev = row[0]
            cur = tuple(row[1:5])
    ranges.append((start, prev, cur))
    return ranges


def flag_ranges(rows, bit):
    ranges = []
    start = prev = None
    for row in rows:
        if (row[5] >> bit) & 1:
            if start is None:
                start = prev = row[0]
            elif row[0] == prev + 1:
                prev = row[0]
            else:
                ranges.append((start, prev))
                start = prev = row[0]
    if start is not None:
        ranges.append((start, prev))
    return ranges


def emit_ranges(lines, name, ranges, pack, comment):
    lines.append(f"// {comment}: {len(ranges)} ranges.")
    lines.append(f"priv const {name}: [(u64, u64, u64); {len(ranges)}] = [")
    row = "    "
    for lo, hi, value in ranges:
        item = f"({lo}, {hi}, {pack(value)}), "
        if len(row) + len(item) > 118:
            lines.append(row.rstrip())
            row = "    "
        row += item
    if row.strip():
        lines.append(row.rstrip())
    lines.append("]")
    lines.append("")


def emit_flag_ranges(lines, name, ranges, comment):
    lines.append(f"// {comment}: {len(ranges)} ranges.")
    lines.append(f"priv const {name}: [(u64, u64); {len(ranges)}] = [")
    row = "    "
    for lo, hi in ranges:
        item = f"({lo}, {hi}), "
        if len(row) + len(item) > 118:
            lines.append(row.rstrip())
            row = "    "
        row += item
    if row.strip():
        lines.append(row.rstrip())
    lines.append("]")
    lines.append("")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crate-dir", type=pathlib.Path, default=None,
                        help="extracted unicode-width crate directory")
    parser.add_argument("--output", type=pathlib.Path,
                        default=pathlib.Path(__file__).resolve().parent.parent / "src" / "tables.blood")
    parser.add_argument("--check", action="store_true",
                        help="do not write; exit 1 if the generated "
                             "tables differ from --output")
    args = parser.parse_args()

    if args.crate_dir is not None:
        crate_dir = args.crate_dir
        rows = extract_rows(crate_dir)
    else:
        req = urllib.request.Request(CRATE_URL, headers={"User-Agent": "blood-unicode-width table generator"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
        with tempfile.TemporaryDirectory(prefix="uw-crate-") as tmp:
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                tar.extractall(tmp, filter="data")
            crate_dir = next(pathlib.Path(tmp).glob("unicode-width-*"))
            rows = extract_rows(crate_dir)

    try:
        validate_rows(rows)
    except ValueError as err:
        print(f"invalid extraction: {err}", file=sys.stderr)
        return 1

    lines = [
        "namespace unicode_width",
        "",
        "// GENERATED by tools/generate_tables.py — do not edit by hand.",
        "//",
        "// Per-codepoint width/state data derived from the Rust",
        "// unicode-width 0.2.3 crate's generated tables (Unicode",
        "// 18.0.0), licensed MIT OR Apache-2.0; see NOTICE. The",
        "// generator extracts (width, state, width_cjk, state_cjk)",
        "// for every Unicode scalar value from that crate and",
        "// compresses contiguous equal runs into the ranges below.",
        "//",
        "// WIDTH_RANGES entries are (first, last, packed) where",
        "// packed = width | width_cjk << 2 | state << 4 |",
        "// state_cjk << 20. State codes are the WidthInfo values",
        "// documented in unicode_width.blood. Ranges are sorted,",
        "// disjoint, and together cover every scalar value, so a",
        "// binary search always finds exactly one entry (surrogate",
        "// codepoints D800..DFFF are the only gap, and they are not",
        "// valid Blood string content).",
        "",
    ]
    emit_ranges(
        lines, "WIDTH_RANGES", width_ranges(rows),
        lambda v: v[0] | (v[2] << 2) | (v[1] << 4) | (v[3] << 20),
        "Width and sequence-state per codepoint",
    )
    for bit, name, comment in FLAG_TABLES:
        emit_flag_ranges(lines, name, flag_ranges(rows, bit), comment)

    text = "\n".join(lines)
    if args.check:
        current = args.output.read_text() if args.output.exists() else ""
        if current != text:
            print(f"{args.output} is stale; rerun without --check",
                  file=sys.stderr)
            return 1
        print(f"{args.output} is up to date "
              f"({len(width_ranges(rows))} width ranges)")
        return 0
    # Atomic write: never leave a half-written tables.blood.
    tmp = args.output.with_suffix(".blood.tmp")
    tmp.write_text(text)
    tmp.replace(args.output)
    print(f"wrote {args.output} ({len(width_ranges(rows))} width ranges)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
