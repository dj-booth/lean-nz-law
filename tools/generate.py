#!/usr/bin/env python3
"""Generate Lean modules from a directory of normalized instrument JSON."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.generate import (  # noqa: E402
    PROV_CHUNK,
    REF_CHUNK,
    REF_CHUNKS_PER_MODULE,
    GenerateError,
    generate,
    load_instruments,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory of instrument JSON")
    parser.add_argument("-o", "--out", type=Path, default=Path("."), help="repository root to write into")
    parser.add_argument("--prov-chunk", type=int, default=PROV_CHUNK, help="target rows per chunk")
    parser.add_argument("--ref-chunk", type=int, default=REF_CHUNK, help="references per kernel check")
    parser.add_argument(
        "--chunks-per-module",
        type=int,
        default=REF_CHUNKS_PER_MODULE,
        help="reference chunks per check module; an instrument with more is split into part modules",
    )
    parser.add_argument(
        "--corpus-index",
        type=Path,
        help="full-corpus id index (tools/corpus_index.py); use the same one as report.py",
    )
    args = parser.parse_args(argv)
    instruments = load_instruments(args.source)
    if not instruments:
        print(f"no instrument JSON in {args.source}", file=sys.stderr)
        return 2
    try:
        corpus = CorpusIds.load(args.corpus_index) if args.corpus_index else None
        written = generate(instruments, args.out, prov_chunk=args.prov_chunk, ref_chunk=args.ref_chunk,
                           corpus=corpus, per_module=args.chunks_per_module)
    except GenerateError as error:
        print(error, file=sys.stderr)
        return 2
    for path in written:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
