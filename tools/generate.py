#!/usr/bin/env python3
"""Generate Lean modules from a directory of normalized instrument JSON."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.generate import GenerateError, generate, load_instruments  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory of instrument JSON")
    parser.add_argument("-o", "--out", type=Path, default=Path("."), help="repository root to write into")
    parser.add_argument("--max-refs", type=int, default=10_000, help="reference budget per proof shard")
    args = parser.parse_args(argv)
    instruments = load_instruments(args.source)
    if not instruments:
        print(f"no instrument JSON in {args.source}", file=sys.stderr)
        return 2
    try:
        written = generate(instruments, args.out, max_refs=args.max_refs)
    except GenerateError as error:
        print(error, file=sys.stderr)
        return 2
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
