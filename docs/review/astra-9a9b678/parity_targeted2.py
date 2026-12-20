"""Locate the Matariki prov 3 paragraphs and the Te Reo Maori empty para.

Committed unchanged from work2/run5/parity_targeted2.py (queue 05 item 0).
"""
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

C = Path(sys.argv[1]) / "xml/act-public"

root = ET.parse(C / "act_public_2022_14_en_2022-04-11.xml").getroot()
parents = {c: p for p in root.iter() for c in p}
for ident in ("LMS557832", "LMS557842"):
    start = next(e for e in root.iter() if e.get("id") == ident)
    kids = list(parents[start])
    i = kids.index(start)
    for part in kids[i:i + 3]:
        provs = [p for p in part.iter("prov")]
        print(ident, part.tag, part.findtext("label"), [(p.findtext("label"), len(list(p.iter("para")))) for p in provs][:6])

root = ET.parse(C / "act_public_2016_17_en_2023-04-05.xml").getroot()
parents = {c: p for p in root.iter() for c in p}
for p in root.iter("para"):
    if not "".join(p.itertext()).strip():
        chain = []
        n = p
        while n in parents:
            n = parents[n]
            if n.find("label") is not None or n.get("id"):
                chain.append(f"{n.tag}:{n.findtext('label') or ''}:{n.get('id') or ''}")
        sibs = [c.tag for c in parents[p]]
        print("empty para under", " < ".join(chain[:5]), "| siblings:", sibs[:8])
