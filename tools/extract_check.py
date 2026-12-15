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

With --expect, the extract's manifest must also match a committed one
(results/extract/manifest.json): the same code revision, file and row
counts, and the same shards with the same uncompressed bytes (row count,
size and jsonl_sha256 of each). This is how a regenerated extract is
checked against the committed manifest. The hashes of the compressed files
are not compared: they depend on the zlib build.

Prints a JSON summary and exits 0 if nothing is wrong, 1 otherwise.

Examples:
  python3 tools/extract_check.py /tmp/extract/manifest.json
  python3 tools/extract_check.py /tmp/extract/manifest.json --expect results/extract/manifest.json

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.extract_format import iter_lines  # noqa: E402
from nzlaw.extract_validate import Validator, check_manifest, compare_manifests  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="manifest.json, a shard directory, or a .jsonl[.gz] file")
    parser.add_argument("--limit", type=int, default=50, help="problems to print (all are counted)")
    parser.add_argument("--allow-missing", action="append", default=[], metavar="TYPE.FIELD",
                        help="let this field be absent (for an extract written to an earlier draft), "
                             "so the other checks still run; e.g. file.lang")
    parser.add_argument("--expect", type=Path, metavar="MANIFEST",
                        help="a committed manifest the extract's own manifest must match")
    args = parser.parse_args(argv)
    source = args.source
    manifest = source if source.name == "manifest.json" else source / "manifest.json"
    problems: list[str] = []
    if manifest.exists():
        problems.extend(check_manifest(manifest))
    if args.expect is not None:
        if not manifest.exists():
            problems.append(f"--expect needs the extract's manifest, and {manifest} does not exist")
        else:
            problems.extend(compare_manifests(json.loads(manifest.read_text(encoding="utf-8")),
                                              json.loads(args.expect.read_text(encoding="utf-8"))))
    validator = Validator(limit=args.limit, allow_missing=frozenset(args.allow_missing))
    for line in iter_lines(source):
        validator.feed(line)
    found, counts = validator.finish()
    total = len(problems) + validator.problem_count
    summary = {
        "source": str(source),
        "manifest_checked": manifest.exists(),
        "expected_manifest": None if args.expect is None else str(args.expect),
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
