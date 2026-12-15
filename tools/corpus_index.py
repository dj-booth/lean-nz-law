#!/usr/bin/env python3
"""Build the full-corpus id index (gzip JSON) that report.py --corpus-index reads.

Every id of every XML file under the corpus directory, with its element kind
and class (host target, non-host target, non-target, or unparsed when the
parser refuses the file), plus history links. Write the index outside the
repository: it is derived from corpus XML, which is not committed.

Example:
  python3 tools/corpus_index.py ~/lean-nz-law-context/corpus/xml \\
      --manifest ~/lean-nz-law-context/corpus/manifest.jsonl -o /tmp/corpus-ids.json.gz
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.ingest import iter_xml_files  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("corpus", type=Path, help="corpus directory (XML files, or subdirectories of them)")
    parser.add_argument("-o", "--out", type=Path, required=True, help="index file to write (.json.gz)")
    parser.add_argument("--manifest", type=Path, help="corpus manifest.jsonl, to name works for history links")
    args = parser.parse_args(argv)
    paths = iter_xml_files([args.corpus]) or sorted(args.corpus.glob("*/*.xml"))
    if not paths:
        print(f"no XML under {args.corpus}", file=sys.stderr)
        return 2
    index = CorpusIds.build(paths, root=args.corpus, manifest=args.manifest,
                            progress=lambda line: print(line, file=sys.stderr, flush=True))
    index.save(args.out)
    print(json.dumps(index.stats()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
