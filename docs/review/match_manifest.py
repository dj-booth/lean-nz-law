#!/usr/bin/env python3
"""Check an extract against another parser's committed manifest, shard by
shard, without that parser's shards (queue 06 addendum A6, item 7).

  python3 docs/review/match_manifest.py EXTRACT OTHER_MANIFEST -o SCRATCH [--json OUT.json]

EXTRACT is an extract in the format of docs/EXTRACT-FORMAT.md (a manifest,
a directory of shards or one .jsonl[.gz] file). OTHER_MANIFEST is another
extract's manifest.json, for example Astra's
results/astra/extract/manifest.json on codex/astra-tooling. The extract is
rewritten in the other manifest's format version (version 1 drops
``non_operative``) with the other side's header line (rebuilt from its
manifest: format, version, parser, parser_revision, corpus_files), cut into
shards of the other manifest's size limit under SCRATCH, and each shard's
row count, first and last file and uncompressed sha256 is compared with the
other manifest's. Every shard equal means the two extracts are
byte-identical in that version.

Exit status: 0 when every shard matches, 1 when some differ.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.extract_format import FIELDS_BY_VERSION, FORMAT, NOTICE, canonical_line, iter_lines, write_shards  # noqa: E402

COMPARED = ("rows", "first_file", "last_file", "jsonl_sha256")


def projected(source: Path, header: dict):
    """The extract's lines in the header's version, with that header."""

    fields = FIELDS_BY_VERSION[header["version"]]
    first = True
    for line in iter_lines(source):
        if first:
            first = False
            yield canonical_line(header)
            continue
        row = json.loads(line)
        keep = fields.get(row.get("type"), row)
        yield canonical_line({key: value for key, value in row.items() if key in keep})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("extract", type=Path)
    parser.add_argument("other_manifest", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True, help="scratch directory for the rewritten shards")
    parser.add_argument("--json", type=Path, help="write the result here too")
    args = parser.parse_args(argv)
    other = json.loads(args.other_manifest.read_text(encoding="utf-8"))
    header = {"type": "header", "format": FORMAT, "version": other["version"], "parser": other["parser"],
              "parser_revision": other["parser_revision"], "corpus_files": other["corpus_files"]}
    mine = write_shards(projected(args.extract, header), args.out, header, other["shard_limit_bytes"])
    differ = []
    for index in range(max(len(mine["shards"]), len(other["shards"]))):
        a = mine["shards"][index] if index < len(mine["shards"]) else {}
        b = other["shards"][index] if index < len(other["shards"]) else {}
        if any(a.get(key) != b.get(key) for key in COMPARED):
            differ.append({"shard": b.get("path") or a.get("path"),
                           "this": {key: a.get(key) for key in COMPARED},
                           "other": {key: b.get(key) for key in COMPARED}})
    result = {
        "other": {key: other[key] for key in ("parser", "parser_revision", "version", "rows")},
        "version_compared": other["version"],
        "shards": {"this": len(mine["shards"]), "other": len(other["shards"]),
                   "equal": max(len(mine["shards"]), len(other["shards"])) - len(differ), "differ": len(differ)},
        "rows": {"this": mine["rows"], "other": other["rows"]},
        "rows_by_type_equal": mine["rows_by_type"] == other["rows_by_type"],
        "first_differences": differ[:20],
        "notice": NOTICE,
    }
    text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0 if not differ and result["rows_by_type_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
