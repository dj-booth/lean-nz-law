#!/usr/bin/env python3
"""Check an extract against the spec in docs/EXTRACT-FORMAT.md.

SOURCE is an extract's manifest.json, a directory of shards (with or
without manifest.json), or one .jsonl / .jsonl.gz file. Every line is
checked: canonical form (sorted keys, no spaces, UTF-8, a newline), the
header first, the fields of each record type and their shapes, the order
(file, record type, ordinal), ordinals 1..n, one file record per file, no
other records for a refused file, the header's file count, and inside each
file that the ids the other records name have id rows of the right kind and
class. With a manifest, every shard's rows, size and uncompressed hash are
checked against it too.

Prints a JSON summary and exits 0 if nothing is wrong, 1 otherwise.

Example:
  python3 tools/extract_check.py /tmp/extract/manifest.json

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.extract_format import Validator, check_manifest, iter_lines  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="manifest.json, a shard directory, or a .jsonl[.gz] file")
    parser.add_argument("--limit", type=int, default=50, help="problems to print (all are counted)")
    parser.add_argument("--allow-missing", action="append", default=[], metavar="TYPE.FIELD",
                        help="let this field be absent (for an extract written to an earlier draft), "
                             "so the other checks still run; e.g. file.lang")
    args = parser.parse_args(argv)
    source = args.source
    manifest = source if source.name == "manifest.json" else source / "manifest.json"
    problems: list[str] = []
    if manifest.exists():
        problems.extend(check_manifest(manifest))
    validator = Validator(limit=args.limit, allow_missing=frozenset(args.allow_missing))
    for line in iter_lines(source):
        validator.feed(line)
    found, counts = validator.finish()
    total = len(problems) + validator.problem_count
    summary = {
        "source": str(source),
        "manifest_checked": manifest.exists(),
        "allowed_missing": sorted(args.allow_missing),
        "lines": validator.lines,
        "files": validator.files,
        "rows_by_type": counts,
        "problems": total,
        "first_problems": (problems + found)[:args.limit],
    }
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0 if total == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
