#!/usr/bin/env python3
"""Normalize PCO legislation XML into JSON.

Every input file is read. A file the parser refuses (markup outside its
checked vocabulary, an unseen attribute value), XML that is not well
formed, or a file whose JSON would overwrite another's is listed in the
refusals file and not written; the run goes on, and the exit code is 2 if
any file was refused (AUDIT-3 item 7). The refusals file defaults to
``<out>.refusals.json``, beside the output directory, so it is never read
as an instrument.

Examples:
  python3 tools/ingest.py fixtures/synthetic -o build/normalized
  python3 tools/ingest.py ~/lean-nz-law-context/corpus/xml --recursive \\
      -o /tmp/corpus-norm --classification pco
  NZ_LEGISLATION_API_KEY=... python3 tools/ingest.py --source api \\
      --work-id act_public_1990_109 -o build/normalized
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.fetch import BotChallenge, FetchError  # noqa: E402
from nzlaw.ingest import (  # noqa: E402
    IngestError,
    ingest_api_work,
    ingest_files,
    iter_xml_files,
    refusal_summary,
)
from nzlaw.parse_xml import UnknownMarkup  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("inputs", nargs="*", type=Path, help="XML files or a directory of them")
    parser.add_argument("-o", "--out", type=Path, required=True, help="directory for JSON")
    parser.add_argument("--source", choices=("files", "api"), default="files")
    parser.add_argument("--work-id", help="work id for --source api, e.g. act_public_1990_109")
    parser.add_argument("--cache", type=Path, default=Path("cache"), help="API cache directory")
    parser.add_argument("--classification", choices=("synthetic", "pco"))
    parser.add_argument("--recursive", action="store_true", help="read XML in subdirectories too")
    parser.add_argument("--refusals", type=Path, help="where to write the refusal list (default <out>.refusals.json)")
    parser.add_argument("--quiet", action="store_true", help="do not print each JSON path")
    args = parser.parse_args(argv)
    try:
        if args.source == "api":
            if not args.work_id:
                parser.error("--source api requires --work-id")
            path = ingest_api_work(args.work_id, args.out, args.cache, classification=args.classification)
            print(path)
            return 0
        if not args.inputs:
            parser.error("pass XML files or a directory")
        files_read = len(iter_xml_files(args.inputs, args.recursive))
        refusals: list[dict] = []
        written = ingest_files(args.inputs, args.out, args.classification, refusals=refusals,
                               recursive=args.recursive)
        if not args.quiet:
            for path in written:
                print(path)
        summary = refusal_summary(files_read, len(written), refusals)
        target = args.refusals or args.out.with_name(args.out.name + ".refusals.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps({"kind": "ingest-refusals", "summary": summary, "refusals": refusals},
                       ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
        counts = {key: summary[key] for key in ("files_read", "normalized", "refused", "refused_by_reason")}
        print(json.dumps(counts), file=sys.stderr)
        if refusals:
            print(f"{len(refusals)} file(s) refused; see {target}", file=sys.stderr)
            return 2
        return 0
    except (BotChallenge, FetchError, IngestError, UnknownMarkup) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
