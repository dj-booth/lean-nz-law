"""Dump 10 chosen parity difference records with their sites, for hand checks.

Committed unchanged from work2/run5/parity_pick.py (queue 05 item 0).
"""
import json
import sys
from pathlib import Path

d = json.loads(Path(sys.argv[1]).read_text())
picks = [("act_public_2016_33", "numbered_structure"), ("act_public_2024_15", "numbered_structure"),
         ("act_public_2025_1", "numbered_structure"), ("act_public_2016_17", "paragraph_breaks"),
         ("act_public_2016_17", "empty_elements"), ("act_public_2022_14", "paragraph_breaks"),
         ("act_public_2026_2", "empty_elements"), ("act_public_2015_75", "headings"),
         ("act_public_2006_61", "headings"), ("act_public_2018_14", "headings")]
out = []
for work, category in picks:
    inst = d["per_instrument"][work]
    for pair in inst["pairs"]:
        hit = [x for x in pair.get("differences", []) if x["category"] == category]
        if hit:
            rec = {"work": work, "title": inst["title"], "file": inst["file"], "site": pair["site"],
                   "basis": pair["basis"], "starts": pair["starts"], "mi_counts": pair["mi"], "en_counts": pair["en"],
                   "difference": hit[0]}
            out.append(rec)
            print(json.dumps(rec, ensure_ascii=False)[:900])
            break
Path(sys.argv[2]).write_text(json.dumps(out, indent=1, ensure_ascii=False))
