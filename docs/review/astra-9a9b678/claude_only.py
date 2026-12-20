"""List Claude-only findings (amendment and defined-term faults) and look for
their ids in every Astra result file.

Committed unchanged from work2/run5/claude_only.py (queue 05 item 0).
"""
import json
import sys
from collections import Counter
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_text())
astra_dir = Path(sys.argv[2])
out = Path(sys.argv[3])
rows = []
for row in report["amendment_faults"]:
    rows.append({"class": "amendment link", "act": row["instrument_title"], "site": row["site"],
                 "target_id": row["target_id"], "reason": row["reason"], "note": row.get("note_identifier")})
seen = Counter()
for row in report["defined_term_faults"]:
    seen[row["reason"]] += 1
    rows.append({"class": "defined-term link", "act": row["instrument_title"], "site": row["site"],
                 "target_id": row["target_id"], "reason": row["reason"]})
for row in report["amendment_chains"].get("undetermined", []):
    rows.append({"class": "amendment link (undetermined)", "act": row["instrument_id"], "site": row["site"],
                 "target_id": row["target_id"], "reason": "undetermined", "note": row["note_identifier"]})
texts = {p.name: p.read_text(encoding="utf-8") for p in sorted(astra_dir.glob("*.json"))}
for r in rows:
    r["in_astra_results"] = sorted(name for name, t in texts.items() if f'"{r["target_id"]}"' in t)
print("defined-term reasons", dict(seen))
for r in rows:
    if r["class"] != "defined-term link" or r["in_astra_results"]:
        print(r["class"], "|", r["act"], r["site"], r["target_id"], "|", r["reason"][:80], "| astra:", r["in_astra_results"])
term_hits = sum(1 for r in rows if r["class"] == "defined-term link" and r["in_astra_results"])
print("defined-term rows whose target id appears in any Astra result:", term_hits, "of",
      sum(1 for r in rows if r["class"] == "defined-term link"))
out.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
