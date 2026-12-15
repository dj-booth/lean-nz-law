"""Compare two report.json files: summary counts and changed rows.

usage: report_diff.py OLD_REPORT_JSON NEW_REPORT_JSON

Prints every summary value that differs, then, for each list of rows in the
report (dangling references, amendment links, ...), the rows only in the old
report and only in the new one. Rows are compared as whole JSON objects.
Ids, counts and the report's own excerpts; structural checks only, not
legal advice.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def flatten(value, prefix=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from flatten(item, f"{prefix}.{key}" if prefix else str(key))
    else:
        yield prefix, value


def main() -> None:
    old = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    new = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    old_flat = dict(flatten(old.get("summary", {})))
    new_flat = dict(flatten(new.get("summary", {})))
    print("summary values that differ:")
    for key in sorted(old_flat.keys() | new_flat.keys()):
        if old_flat.get(key) != new_flat.get(key):
            print(f"  {key}: {old_flat.get(key)!r} -> {new_flat.get(key)!r}")
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if not (isinstance(a, list) and isinstance(b, list)) or a == b:
            continue
        a_rows = [json.dumps(row, sort_keys=True, ensure_ascii=False) for row in a]
        b_rows = [json.dumps(row, sort_keys=True, ensure_ascii=False) for row in b]
        gone = [row for row in a_rows if row not in set(b_rows)]
        came = [row for row in b_rows if row not in set(a_rows)]
        print(f"\n{key}: {len(a)} -> {len(b)} rows; only old {len(gone)}, only new {len(came)}")
        for row in gone[:10]:
            print("  - " + row[:900])
        for row in came[:10]:
            print("  + " + row[:900])


if __name__ == "__main__":
    main()
