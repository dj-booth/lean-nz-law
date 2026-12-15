"""Print the examples of chosen difference groups from xreview.json.

Committed unchanged from work2/run5/xreview_examples.py (queue 05 item 0).
"""
import json
import sys
from pathlib import Path

d = json.loads(Path(sys.argv[1]).read_text())
want_metric, want_category = sys.argv[2], sys.argv[3]
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 99
shown = 0
for source, act in d["acts"].items():
    for g in act["differences"]:
        if g["metric"] != want_metric or (g["category"] + (":" + g["detail"] if g["detail"] else "")) != want_category:
            continue
        print(f"== {source} {act['title']} {g['metric']} {g['category']} {g['detail']} count={g['count']}")
        for e in g["examples"]:
            print(f"  ref {e['ref_index']} <{e['element']}> href={e['href']} anchor={e['anchor_id']} astra={e['astra_outcome']} excl={e['astra_scope_exclusion']}")
            for row in e["claude_rows"]:
                print("    claude:", json.dumps(row, ensure_ascii=False)[:400])
            for line in e["excerpt"]:
                print("    |", line[:200])
        shown += 1
        if shown >= limit:
            sys.exit()
