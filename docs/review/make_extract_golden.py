#!/usr/bin/env python3
"""Write tests/golden/extract/synthetic.jsonl, the canonical extract of the
synthetic fixtures (fixtures/synthetic/normalized), as tools/extract.py
writes it (queue 07 item 2).

The header's parser_revision is a hash of the extract code, so it changes
with every edit to that code. The golden file holds the placeholder
PLACEHOLDER there instead, and tests/test_extract.py puts the same
placeholder into a fresh extract before it compares the bytes. Every other
byte is compared.

Run this only after a change that is meant to change the extract, then read
the diff of the golden file by hand before committing it:

  python3 docs/review/make_extract_golden.py

Structural checks only, not legal advice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import extract  # noqa: E402
from nzlaw.extract_format import canonical_line, iter_lines  # noqa: E402

SYNTHETIC = ROOT / "fixtures" / "synthetic" / "normalized"
GOLDEN = ROOT / "tests" / "golden" / "extract" / "synthetic.jsonl"
PLACEHOLDER = "sha256:(the hash of the extract code; varies)"


def synthetic_lines() -> list[bytes]:
    """The synthetic extract, with the placeholder revision in its header."""

    with TemporaryDirectory() as tmp:
        extract.build(SYNTHETIC, None, None, Path(tmp) / "extract")
        lines = list(iter_lines(Path(tmp) / "extract"))
    header = json.loads(lines[0])
    header["parser_revision"] = PLACEHOLDER
    return [canonical_line(header)] + lines[1:]


def main() -> int:
    data = b"".join(synthetic_lines())
    GOLDEN.write_bytes(data)
    print(f"{GOLDEN.relative_to(ROOT)}: {data.count(b'\n')} lines, {len(data)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
