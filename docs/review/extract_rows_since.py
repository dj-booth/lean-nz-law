"""Check that an extract's rows equal an earlier revision's, apart from the header (queue 10 item 1).

A change to the parser's code changes the header's ``parser_revision``
(tools/extract.py hashes the code), so the first shard's hash changes even
when no row does. This script takes a freshly written extract and the
manifest committed at an earlier revision (``git show
REV:results/extract/manifest.json``) and checks that:

- both have the same row count and shard count;
- every shard but the first has the same uncompressed bytes (rows, size,
  ``jsonl_sha256``);
- the first shard, with the earlier ``parser_revision`` put back into its
  header line, has the earlier ``jsonl_sha256``: so every row of it but the
  header is the same too.

Prints a JSON summary; exits 0 when every row but the header is the same, 1
otherwise. Reads local files only. Structural checks only, not legal advice.

usage: extract_rows_since.py EXTRACT_DIR OLD_MANIFEST
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    extract, old_path = Path(argv[0]), Path(argv[1])
    new = json.loads((extract / "manifest.json").read_text(encoding="utf-8"))
    old = json.loads(old_path.read_text(encoding="utf-8"))
    key = ("rows", "jsonl_bytes", "jsonl_sha256")
    differ = [index for index, (a, b) in enumerate(zip(old["shards"], new["shards"]))
              if tuple(a[k] for k in key) != tuple(b[k] for k in key)]
    with gzip.open(extract / new["shards"][0]["path"], "rb") as handle:
        data = handle.read()
    header, rest = data.split(b"\n", 1)
    fresh_first = hashlib.sha256(data).hexdigest() == new["shards"][0]["jsonl_sha256"]
    swapped = header.replace(new["parser_revision"].encode(), old["parser_revision"].encode())
    first_rows_same = hashlib.sha256(swapped + b"\n" + rest).hexdigest() == old["shards"][0]["jsonl_sha256"]
    summary = {
        "rows": [old["rows"], new["rows"]],
        "shards": [len(old["shards"]), len(new["shards"])],
        "parser_revision": [old["parser_revision"], new["parser_revision"]],
        "shards_differing": [new["shards"][index]["path"] for index in differ],
        "first_shard_matches_its_manifest": fresh_first,
        "first_shard_same_but_its_header": first_rows_same,
    }
    same = (old["rows"] == new["rows"] and len(old["shards"]) == len(new["shards"]) and fresh_first
            and set(differ) <= {0} and first_rows_same)
    summary["every_row_but_the_header_is_the_same"] = same
    print(json.dumps(summary, indent=1))
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
