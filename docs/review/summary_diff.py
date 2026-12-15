"""Compare two report-summary.json files value by value.

Flattens both summaries (``docs/review/report_summary.py`` output) to dotted
keys and prints every value that differs, as ``key: old -> new``, then the
keys present on one side only. Lists are compared whole. Backs the before and
after counts quoted in docs/PILOT-claude.md (queue 09).

usage: summary_diff.py OLD_SUMMARY_JSON NEW_SUMMARY_JSON [PREFIX ...]

With PREFIX arguments, only keys starting with one of them are printed.
Structural checks only, not legal advice.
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


def main(argv: list[str]) -> int:
    old = dict(flatten(json.loads(Path(argv[0]).read_text(encoding="utf-8"))))
    new = dict(flatten(json.loads(Path(argv[1]).read_text(encoding="utf-8"))))
    prefixes = tuple(argv[2:])

    def wanted(key: str) -> bool:
        return not prefixes or key.startswith(prefixes)

    for key in sorted(set(old) & set(new)):
        if old[key] != new[key] and wanted(key):
            print(f"{key}: {json.dumps(old[key], ensure_ascii=False)[:200]} -> "
                  f"{json.dumps(new[key], ensure_ascii=False)[:200]}")
    for key in sorted(set(old) - set(new)):
        if wanted(key):
            print(f"only old: {key} = {json.dumps(old[key], ensure_ascii=False)[:200]}")
    for key in sorted(set(new) - set(old)):
        if wanted(key):
            print(f"only new: {key} = {json.dumps(new[key], ensure_ascii=False)[:200]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
