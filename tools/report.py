#!/usr/bin/env python3
"""Write a defect report (JSON and Markdown) for normalized instruments."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.instruments import InstrumentStore  # noqa: E402
from nzlaw.report import COUNTS_FILE, write_diagnostics, write_report  # noqa: E402


def default_refusals(source: Path) -> Path | None:
    """The refusal list tools/ingest.py writes beside its output directory
    (``<out>.refusals.json``), if it is there."""

    source = Path(source)
    path = source.with_name(source.name + ".refusals.json")
    return path if path.is_file() else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory of instrument JSON")
    parser.add_argument("-o", "--out", type=Path, required=True, help="directory for the report")
    parser.add_argument(
        "--corpus-index",
        type=Path,
        help="full-corpus id index from tools/corpus_index.py; splits unverified references",
    )
    parser.add_argument(
        "--diagnostics",
        type=Path,
        help="also write internal diagnostics (not findings) to this directory",
    )
    parser.add_argument(
        "--parity",
        type=Path,
        help="te reo parity results from tools/tereo_parity.py; adds the loaded instruments' pairs",
    )
    parser.add_argument(
        "--refusals",
        type=Path,
        help="the ingest's refusal list for SOURCE (default: SOURCE.refusals.json beside it, if there is one); "
             "its counts go into the coverage warnings",
    )
    args = parser.parse_args(argv)
    # Held compressed and read one at a time, without the fields no check
    # reads (nzlaw.instruments; queue 09 item 4). The report is the same,
    # byte for byte, as from every instrument held in memory at once.
    instruments = InstrumentStore.load(args.source)
    corpus = CorpusIds.load(args.corpus_index) if args.corpus_index else None
    parity = json.loads(args.parity.read_text(encoding="utf-8")) if args.parity else None
    refusals_path = args.refusals or default_refusals(args.source)
    refusals = json.loads(refusals_path.read_text(encoding="utf-8")) if refusals_path else None
    # The report names the file, not where it is on this machine.
    json_path, md_path = write_report(instruments, args.out, corpus, parity, refusals,
                                      refusals_path.name if refusals_path else None)
    print(json_path)
    print(md_path)
    print(json_path.parent / COUNTS_FILE)
    if args.diagnostics:
        print(write_diagnostics(instruments, args.diagnostics))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
