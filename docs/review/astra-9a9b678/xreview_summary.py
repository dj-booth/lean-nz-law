"""Summarize xreview.json: per Act and metric, Astra vs Claude, by cause.

Committed unchanged from work2/run5/xreview_summary.py (queue 05 item 0).
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

d = json.loads(Path(sys.argv[1]).read_text())
by_cause = Counter()
rows = []
for source, act in d["acts"].items():
    ca, cc = act["counts"]["astra"], act["counts"]["claude"]
    for metric in sorted(set(ca) | set(cc)):
        a, c = ca.get(metric, 0), cc.get(metric, 0)
        if a == c and not any(g["metric"] == metric for g in act["differences"]):
            continue
        causes = Counter()
        for g in act["differences"]:
            if g["metric"] == metric:
                key = g["category"] + (":" + g["detail"] if g["detail"] else "")
                causes[key] += g["count"]
                by_cause[(metric, key)] += g["count"]
        rows.append((source, act["title"], metric, a, c, dict(causes)))
for r in rows:
    print(f"{r[0]:22s} {r[2]:18s} astra {r[3]:5d} claude {r[4]:5d} {r[5]}")
print()
print("totals by metric and cause:")
for (metric, key), n in sorted(by_cause.items()):
    print(f"  {metric:18s} {key:40s} {n}")
