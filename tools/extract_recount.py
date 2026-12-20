#!/usr/bin/env python3
"""Recount the report's reference findings from a version 3 extract alone.

Reads a canonical extract of format version 3 (docs/EXTRACT-FORMAT.md) once,
one file at a time, and counts what tools/report.py counts for its
reference findings: dangling references, references to repealed and
expired targets and to repealed instruments, type mismatches, unverified
external references, defined-term faults, references by kind, and the
same over live sites and over non-operative matter read as host text. No
XML and no normalized JSON is read (nzlaw.extract_recount says what is and
is not reproduced).

SOURCE is a manifest.json, a directory of shards or one .jsonl[.gz] file.
The counts are written as JSON (to -o, or stdout).

With --expect-report, the counts are compared with a report: a full
report.json from tools/report.py, or a committed report-summary.json
(docs/review/report_summary.py; it has no non-operative section, so that
section is left out). Both sides are put in one shape and serialized the
same way, and their bytes must be equal.

The peak resident memory of this process is measured after the run (as
Astra's reader does) and printed to stderr; above --max-rss-mib (default
1024) the run fails.

Exit status: 0 when the recount ran (and, with --expect-report, equals the
report byte for byte, and the peak is under the limit); 1 when it differs
from the report or the peak is over the limit; 2 when the extract cannot be
recounted exactly (an earlier format version, a refused file, two read
files with one root id, a broken stream).

Examples:
  python3 tools/extract_recount.py <scratch>/extract/manifest.json -o <scratch>/recount.json \\
      --expect-report results/corpus/report-summary.json
  python3 tools/extract_recount.py <scratch>/extract --expect-report <scratch>/report/report.json

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import resource
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.extract_recount import RecountError, compare, recount  # noqa: E402


def peak_bytes() -> int:
    """The peak resident memory of this process so far."""

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="a version 3 extract: manifest.json, shard directory or .jsonl[.gz]")
    parser.add_argument("-o", "--out", type=Path, help="write the counts here (default: stdout)")
    parser.add_argument("--expect-report", type=Path, metavar="REPORT",
                        help="a report.json or report-summary.json the counts must equal byte for byte")
    parser.add_argument("--max-rss-mib", type=int, default=1024,
                        help="fail when the peak resident memory reaches this many MiB (default %(default)s)")
    args = parser.parse_args(argv)
    try:
        counts = recount(args.source)
    except RecountError as error:
        print(f"cannot recount: {error}", file=sys.stderr)
        return 2
    text = json.dumps(counts, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    code = 0
    if args.expect_report is not None:
        report = json.loads(args.expect_report.read_text(encoding="utf-8"))
        result = compare(counts, report)
        if result["equal"]:
            print(f"equal to {args.expect_report.name}, byte for byte ({result['bytes']:,} bytes of counts; "
                  f"sections {', '.join(result['sections'])})", file=sys.stderr)
        else:
            code = 1
            print(f"differs from {args.expect_report.name} in {len(result['differences'])} place(s):",
                  file=sys.stderr)
            for line in result["differences"][:50]:
                print(f"  {line}", file=sys.stderr)
    peak = peak_bytes()
    limit = args.max_rss_mib * 2**20
    print(f"peak resident memory {peak:,} bytes ({peak / 2**20:,.0f} MiB; limit {args.max_rss_mib:,} MiB)",
          file=sys.stderr)
    if peak >= limit:
        print("the recount reached its memory limit", file=sys.stderr)
        code = 1
    return code


if __name__ == "__main__":
    raise SystemExit(main())
