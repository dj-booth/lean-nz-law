"""Compare two report.json files key by key: lists as sets of rows (JSON with
sorted keys), dicts field by field. Prints only what differs, with up to three
rows each way. Backs the "nothing else changed" statements about the pilot
report in docs/PILOT-claude.md.

usage: diff_reports.py <old report.json> <new report.json>
"""
import json
import sys

old, new = (json.load(open(path, encoding="utf-8")) for path in sys.argv[1:3])
for key in sorted(set(old) | set(new)):
    a, b = old.get(key), new.get(key)
    if a == b:
        continue
    if isinstance(a, list) and isinstance(b, list):
        sa = {json.dumps(row, sort_keys=True) for row in a}
        sb = {json.dumps(row, sort_keys=True) for row in b}
        print(f"{key}: {len(a)} -> {len(b)} rows; {len(sa - sb)} only old, {len(sb - sa)} only new")
        for row in list(sa - sb)[:3]:
            print("  old:", row[:300])
        for row in list(sb - sa)[:3]:
            print("  new:", row[:300])
    elif isinstance(a, dict) and isinstance(b, dict):
        for sub in sorted(set(a) | set(b)):
            if a.get(sub) != b.get(sub):
                print(f"{key}.{sub}: {json.dumps(a.get(sub))[:300]} -> {json.dumps(b.get(sub))[:300]}")
    else:
        print(f"{key}: changed")
