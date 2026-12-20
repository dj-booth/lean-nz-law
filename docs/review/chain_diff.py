"""Compare two sets of amendment-chain rows, key by key.

Each input is a report.json (its ``amendment_chain_findings``) or a rows file
written by ``chain_rows.py`` (``.jsonl.gz``). Rows are keyed as chain_rows.py
keys them ("instrument id|check|holder path|note id or amended provision",
"#2" for a repeat). Prints the counts by check on each side, then every row
only in the old set, every row only in the new set, and every row whose key is
on both sides with fields that differ (the fields named). Backs the "which
rows changed" statements of queue 09 item 1 in docs/PILOT-claude.md.

usage: chain_diff.py OLD NEW [--json OUT.json]

Structural checks only, not legal advice.
"""

from __future__ import annotations

import collections
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from chain_rows import base_key  # noqa: E402


def load(path: str) -> dict[str, dict]:
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            rows = [json.loads(line) for line in handle]
        return {row.pop("key"): row for row in rows}
    rows = json.loads(Path(path).read_text(encoding="utf-8"))["amendment_chain_findings"]
    seen: dict[str, int] = {}
    keyed = {}
    for row in rows:
        base = base_key(row)
        seen[base] = seen.get(base, 0) + 1
        keyed[base if seen[base] == 1 else f"{base}#{seen[base]}"] = row
    return keyed


def brief(row: dict) -> str:
    bits = [row["check"], row["instrument_title"], row["holder_path"]]
    if row.get("note_id"):
        bits.append(f"note {row['note_id']}")
    if row.get("note_date") is not None or "note_date" in row:
        bits.append(str(row.get("note_date")))
    for key in ("amending_work_id", "note_identifier", "identifier_work_id", "link_holder_work_id", "named_path"):
        if row.get(key):
            bits.append(f"{key}={row[key]}")
    return "; ".join(bits)


def main(argv: list[str]) -> int:
    out = None
    if "--json" in argv:
        at = argv.index("--json")
        out = Path(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    old, new = load(argv[0]), load(argv[1])
    print("old by check:", dict(sorted(collections.Counter(row["check"] for row in old.values()).items())),
          len(old))
    print("new by check:", dict(sorted(collections.Counter(row["check"] for row in new.values()).items())),
          len(new))
    gone = sorted(set(old) - set(new))
    added = sorted(set(new) - set(old))
    changed = {key: sorted(field for field in set(old[key]) | set(new[key]) if old[key].get(field) != new[key].get(field))
               for key in sorted(set(old) & set(new)) if old[key] != new[key]}
    print(f"only old: {len(gone)}")
    for key in gone:
        print("  -", brief(old[key]))
    print(f"only new: {len(added)}")
    for key in added:
        print("  +", brief(new[key]))
    print(f"same key, fields changed: {len(changed)}")
    by_fields = collections.Counter(tuple(fields) for fields in changed.values())
    for fields, number in by_fields.most_common():
        print(f"  {number} rows: {', '.join(fields)}")
    if out:
        out.write_text(json.dumps({"only_old": [{"key": key, **old[key]} for key in gone],
                                   "only_new": [{"key": key, **new[key]} for key in added],
                                   "changed": [{"key": key, "fields": fields, "old": {f: old[key].get(f) for f in fields},
                                                "new": {f: new[key].get(f) for f in fields}}
                                               for key, fields in changed.items()],
                                   "note": "Structural checks of published text, not legal advice."},
                                  indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
