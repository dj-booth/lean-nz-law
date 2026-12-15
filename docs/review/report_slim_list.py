#!/usr/bin/env python3
"""tools/report.py with every instrument held in memory at once, as before
queue 09 item 4, but each slimmed by ``nzlaw.instruments.for_report``.

It measures the first, cheap step of queue 10 item 3 on its own (drop the
fields no check reads) before the store. Same arguments and output as
tools/report.py; the report must be byte-identical to both.

usage: report_slim_list.py NORM -o OUT [--corpus-index IDS] [--parity PARITY]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.instruments import for_report  # noqa: E402
from nzlaw.report import write_report  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument("--corpus-index", type=Path)
    parser.add_argument("--parity", type=Path)
    args = parser.parse_args(argv)
    # The order of nzlaw.generate.load_instruments: path order, then a
    # stable sort by id.
    instruments = [for_report(json.loads(path.read_text(encoding="utf-8")))
                   for path in sorted(args.source.glob("*.json"))]
    instruments.sort(key=lambda item: item["id"])
    corpus = CorpusIds.load(args.corpus_index) if args.corpus_index else None
    parity = json.loads(args.parity.read_text(encoding="utf-8")) if args.parity else None
    for path in write_report(instruments, args.out, corpus, parity):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
