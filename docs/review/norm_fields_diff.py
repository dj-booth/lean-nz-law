"""Compare two normalized directories, ignoring named keys.

usage: norm_fields_diff.py OLD_NORM_DIR NEW_NORM_DIR KEY [KEY ...]

Drops every KEY, at any depth, from both sides of each pair of normalized
JSON files with the same name, and compares what is left. Prints the files
that still differ (and the first differing path in each), the files on one
side only, and, for each KEY, how many objects carry it on each side and how
many of those values are non-empty. Exits 1 if anything other than the
named keys differs.

AUDIT-5 item 5 uses it to show that its parser change only renames
``note_amending_legs`` to ``note_cited_hrefs`` and adds ``citation_titles``.
Structural checks only, not legal advice.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def strip(value, keys, tally, side):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in keys:
                tally[(side, key, "objects")] += 1
                if item:
                    tally[(side, key, "non-empty")] += 1
                continue
            out[key] = strip(item, keys, tally, side)
        return out
    if isinstance(value, list):
        return [strip(item, keys, tally, side) for item in value]
    return value


def first_difference(a, b, path="$"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        for key in sorted(a.keys() | b.keys()):
            if key not in a or key not in b:
                return f"{path}.{key}"
            found = first_difference(a[key], b[key], f"{path}.{key}")
            if found:
                return found
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path} (length {len(a)} -> {len(b)})"
        for number, (x, y) in enumerate(zip(a, b)):
            found = first_difference(x, y, f"{path}[{number}]")
            if found:
                return found
        return None
    return None if a == b else path


def main() -> None:
    old_dir, new_dir, keys = Path(sys.argv[1]), Path(sys.argv[2]), set(sys.argv[3:])
    old = {path.name: path for path in old_dir.glob("*.json")}
    new = {path.name: path for path in new_dir.glob("*.json")}
    tally = Counter()
    differ = []
    for name in sorted(old.keys() & new.keys()):
        a = strip(json.loads(old[name].read_text(encoding="utf-8")), keys, tally, "old")
        b = strip(json.loads(new[name].read_text(encoding="utf-8")), keys, tally, "new")
        if a != b:
            differ.append((name, first_difference(a, b)))
    print(f"files compared: {len(old.keys() & new.keys())}; differ beyond {sorted(keys)}: {len(differ)}")
    for name, where in differ[:20]:
        print("   ", name, where)
    print(f"only old: {len(old.keys() - new.keys())}; only new: {len(new.keys() - old.keys())}")
    for key in sorted(keys):
        for side in ("old", "new"):
            print(f"  {side} {key}: {tally[(side, key, 'objects')]} objects, "
                  f"{tally[(side, key, 'non-empty')]} non-empty")
    raise SystemExit(1 if differ or old.keys() != new.keys() else 0)


if __name__ == "__main__":
    main()
