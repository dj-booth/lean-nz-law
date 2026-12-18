#!/usr/bin/env python3
"""Write tests/golden/extract/synthetic.jsonl and synthetic-v3.jsonl, the
canonical extract of the synthetic fixtures (fixtures/synthetic/normalized)
in format versions 2 and 3, as tools/extract.py writes them (queue 07
item 2, queue 12).

The header's parser_revision is a hash of the extract code, so it changes
with every edit to that code. The golden files hold the placeholder
PLACEHOLDER there instead, and tests/test_extract.py puts the same
placeholder into a fresh extract before it compares the bytes. Every other
byte is compared.

Run this only after a change that is meant to change the extract, then read
the diff of the golden files by hand before committing them:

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
GOLDEN_V3 = ROOT / "tests" / "golden" / "extract" / "synthetic-v3.jsonl"
PLACEHOLDER = "sha256:(the hash of the extract code; varies)"


def synthetic_lines(version: int = 2) -> list[bytes]:
    """The synthetic extract in format ``version``, with the placeholder
    revision in its header."""

    with TemporaryDirectory() as tmp:
        extract.build(SYNTHETIC, None, None, Path(tmp) / "extract", version=version)
        lines = list(iter_lines(Path(tmp) / "extract"))
    header = json.loads(lines[0])
    header["parser_revision"] = PLACEHOLDER
    return [canonical_line(header)] + lines[1:]


def main() -> int:
    for path, version in ((GOLDEN, 2), (GOLDEN_V3, 3)):
        data = b"".join(synthetic_lines(version))
        path.write_bytes(data)
        print(f"{path.relative_to(ROOT)}: version {version}, {data.count(b'\n')} lines, {len(data)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
