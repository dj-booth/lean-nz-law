"""List the longest strings in the committed JSON results, by file and key.

Review evidence for the README's sentence that the results quote only
titles and short excerpts of legislation (queue 10 item 7): every string of
at least MIN_LEN characters in a committed `results/` JSON file, grouped by
file and key, with the longest first.

usage (repo root), offline:
  python3 docs/review/result_strings.py [MIN_LEN]

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    min_len = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    names = subprocess.run(["git", "-C", str(ROOT), "ls-files", "results"], capture_output=True, text=True,
                           check=True).stdout.split()
    groups = collections.Counter()
    longest: dict[tuple[str, str], tuple[int, str]] = {}

    def walk(value, name, key=None):
        if isinstance(value, str):
            if len(value) >= min_len:
                groups[(name, key)] += 1
                if len(value) > longest.get((name, key), (0, ""))[0]:
                    longest[(name, key)] = (len(value), value[:110])
        elif isinstance(value, dict):
            for inner, item in value.items():
                walk(item, name, inner)
        elif isinstance(value, list):
            for item in value:
                walk(item, name, key)

    skipped = [name for name in names if not name.endswith(".json")]
    for name in names:
        if name.endswith(".json"):
            walk(json.loads((ROOT / name).read_text(encoding="utf-8")), name)
    print(f"strings of {min_len}+ characters: {sum(groups.values())}; files not read (not JSON): {skipped}")
    for (name, key), (length, start) in sorted(longest.items(), key=lambda item: -item[1][0]):
        print(f"{length:5} longest of {groups[(name, key)]:4} | {name} | {key} | {start}")


if __name__ == "__main__":
    main()
