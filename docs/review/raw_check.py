#!/usr/bin/env python3
"""Scratch: raw XML lines for a reference (by ordinal) and its target id, for hand checks.

usage: raw_check.py <xml file> <ref_index> <target id>
Prints the raw source line holding the ref_index-th reference element (document
order, the parser's "refs" order), the full ancestor chain with deletion-status
and quote flags, and the raw line with the target's id attribute.

Committed from work2/run4/raw_check.py in queue 05 item 0, as it was run for AUDIT-3 item 1 (called by raw_check_batch.py).
Hardcoded paths are now relative to this file or to the home directory.
It measured the code of that time and was not re-run at a later commit.
"""
import re
import sys
import xml.etree.ElementTree as ET

path, ref_index, target = sys.argv[1], int(sys.argv[2]), sys.argv[3]
REF = {"intref", "extref", "leg-title", "term", "amending-provision", "pageref"}
root = ET.parse(path).getroot()
parent = {c: p for p in root.iter() for c in p}
refs = [el for el in root.iter() if el.tag in REF]
el = refs[ref_index]
chain = []
node = el
while node in parent:
    node = parent[node]
    flags = [f"{k}={v}" for k, v in node.attrib.items() if k in ("deletion-status", "quote", "in.amend")]
    lab = node.find("label")
    chain.append(node.tag + (f"[{node.get('id')}]" if node.get("id") else "") +
                 (f"<{''.join(lab.itertext()).strip()}>" if lab is not None else "") + (f"({','.join(flags)})" if flags else ""))
print("REF:", el.tag, el.attrib, repr("".join(el.itertext())))
print("CHAIN:", " > ".join(reversed(chain)))
text = open(path, encoding="utf-8").read()
for pattern in (f'href="{target}"', f'id="{target}"'):
    for match in re.finditer(re.escape(pattern), text):
        start = text.rfind("<", 0, match.start())
        line_no = text.count("\n", 0, match.start()) + 1
        print(f"{pattern} line {line_no}:", text[start:start + 260].replace("\n", " "))
