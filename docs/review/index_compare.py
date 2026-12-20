"""Compare two corpus indexes key by key, optionally ignoring some keys.

Review evidence for queue 09 item 6 (`docs/PILOT-claude.md`): the index
built with the title route equals the item 3 index in every key but the new
`titles`, which it lists.

usage (repo root), offline:
  python3 docs/review/index_compare.py OLD.json.gz NEW.json.gz [KEY ...]

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys


def main() -> None:
    old_path, new_path, *ignore = sys.argv[1:]
    with gzip.open(old_path, "rt", encoding="utf-8") as handle:
        old = json.load(handle)
    with gzip.open(new_path, "rt", encoding="utf-8") as handle:
        new = json.load(handle)
    differ = 0
    for key in sorted(set(old) | set(new)):
        if key in ignore:
            print(f"{key}: not compared ({len(new.get(key) or {})} entries in the new index)")
            continue
        a = json.dumps(old.get(key), sort_keys=True).encode()
        b = json.dumps(new.get(key), sort_keys=True).encode()
        same = a == b
        differ += not same
        print(f"{key}: {'same' if same else 'DIFFERENT'} ({hashlib.sha256(b).hexdigest()[:12]})")
    for title, works in sorted((new.get("titles") or {}).items()):
        print("  title:", title, works)
    print("keys that differ:", differ)


if __name__ == "__main__":
    main()
