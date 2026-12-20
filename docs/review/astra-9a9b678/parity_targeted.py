"""Targeted parity checks at the exact sites Astra names.

Committed unchanged from work2/run5/parity_targeted.py (queue 05 item 0).
"""
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

C = Path(sys.argv[1]) / "xml/act-public"
LANG = "{http://www.w3.org/XML/1998/namespace}lang"


def load(name):
    root = ET.parse(C / name).getroot()
    serial = {i: e for i, e in enumerate(root.iter(), 1)}
    parents = {c: p for p in root.iter() for c in p}
    return root, serial, parents


def run(start, other, parents):
    kids = list(parents[start])
    i = kids.index(start)
    stop = kids.index(other) if other in kids and kids.index(other) > i else len(kids)
    return kids[i:stop]


# Whakatohea: the 7th subprov of each run, its label-paras.
root, serial, parents = load("act_public_2024_15_en_2024-06-04B.xml")
for spec, other in ((402, 745), (745, 402)):
    nodes = run(serial[spec], serial[other], parents)
    subs = [n for n in nodes if n.tag == "subprov"]
    s7 = subs[6]
    print("Whakatohea run", spec, "subprov", s7.findtext("label"), "label-paras:",
          [lp.findtext("label") for lp in s7.iter("label-para")],
          "|", " ".join("".join(s7.itertext()).split())[:160])

# Taranaki Maunga: the para at #68 and its children.
root, serial, parents = load("act_public_2025_1_en_2025-02-01B.xml")
p68 = serial[68]
print("Taranaki para#68 children:", [(c.tag, c.findtext("label"), c.get(LANG)) for c in p68])
for pos in (71, 75):
    e = serial[pos]
    print("  #", pos, e.tag, "label", e.findtext("label"), "lang", e.get(LANG), "|", " ".join("".join(e.itertext()).split())[:140])

# Te Ture mo Te Reo Maori 2016: schedule 7 / part 2 paragraphs, and schedule 2 / head1 A.
root, serial, parents = load("act_public_2016_17_en_2023-04-05.xml")
mi = next(e for e in root.iter() if e.get("id") == "DLM6747276")
en = next(e for e in root.iter() if e.get("id") == "DLM6174614")
for name, start in (("mi", mi), ("en", en)):
    nodes = run(start, en if start is mi else mi, parents)
    scheds = [n for n in nodes if n.tag == "schedule"]
    s7 = scheds[6]
    parts = [p for p in s7.iter("part")]
    p2 = parts[1] if len(parts) > 1 else None
    paras = list(p2.iter("para")) if p2 is not None else []
    print("TeReo", name, "schedule", s7.findtext("label"), "part", p2.findtext("label") if p2 is not None else None,
          "paras", len(paras), "empty", sum(1 for p in paras if not "".join(p.itertext()).strip()))
    s2 = scheds[1]
    h = next(iter(s2.iter("head1")), None)
    if h is not None:
        kids = [(c.tag, bool("".join(c.itertext()).strip())) for c in h][:6]
        print("   schedule", s2.findtext("label"), "head1", h.findtext("label"), "first children:", kids)

# Matariki: part 1 / prov 3 in each language.
root, serial, parents = load("act_public_2022_14_en_2022-04-11.xml")
for ident in ("LMS557832", "LMS557842"):
    start = next(e for e in root.iter() if e.get("id") == ident)
    other = next(e for e in root.iter() if e.get("id") == ({"LMS557832": "LMS557842", "LMS557842": "LMS557832"}[ident]))
    nodes = run(start, other, parents)
    parts = [n for n in nodes if n.tag == "part"]
    p1 = parts[1] if len(parts) > 2 else parts[0]
    provs = list(p1.iter("prov"))
    pr3 = provs[2] if len(provs) > 2 else None
    paras = list(pr3.iter("para")) if pr3 is not None else []
    print("Matariki", ident, "part", p1.findtext("label"), "prov", pr3.findtext("label") if pr3 is not None else None,
          "heading", pr3.findtext("heading") if pr3 is not None else None, "paras", len(paras))
