#!/usr/bin/env python3
"""Normalize PCO legislation XML into JSON.

Examples:
  python3 tools/ingest.py fixtures/synthetic -o build/normalized
  NZ_LEGISLATION_API_KEY=... python3 tools/ingest.py --source api \\
      --work-id act_public_1990_109 -o build/normalized
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.fetch import BotChallenge, FetchError  # noqa: E402
from nzlaw.ingest import IngestError, ingest_api_work, ingest_files  # noqa: E402
from nzlaw.parse_xml import UnknownMarkup  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="*", type=Path, help="XML files or a directory of them")
    parser.add_argument("-o", "--out", type=Path, required=True, help="directory for JSON")
    parser.add_argument("--source", choices=("files", "api"), default="files")
    parser.add_argument("--work-id", help="work id for --source api, e.g. act_public_1990_109")
    parser.add_argument("--cache", type=Path, default=Path("cache"), help="API cache directory")
    parser.add_argument("--classification", choices=("synthetic", "pco"))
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
        for path in ingest_files(args.inputs, args.out, args.classification):
            print(path)
        return 0
    except (BotChallenge, FetchError, IngestError, UnknownMarkup) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
