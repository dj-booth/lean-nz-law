"""Hand-check parity difference records against the XML.

A run is the start element and its following siblings, up to the other
run's start when both share a parent, else to the end of the parent. For
each run: descendant tag counts, the labels of numbered children, empty
paras, and the first few child tags. Prints both runs side by side.

Committed unchanged from work2/run5/parity_check.py (queue 05 item 0).
"""
import json
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

LANG = "{http://www.w3.org/XML/1998/namespace}lang"
recs = json.loads(Path(sys.argv[1]).read_text())
corpus = Path(sys.argv[2])
refusals = json.loads(Path(sys.argv[3]).read_text())
refused = {r["file"] for r in refusals["refusals"]}
TAGS = ("subprov.crosshead", "subprov", "para", "label-para", "heading", "preamble.headlev2", "crosshead", "prov")


def locate(root, spec, serial):
    if "#" in spec:
        tag, pos = spec.split("#")
        el = serial[int(pos)]
        assert el.tag == tag, (spec, el.tag)
        return el
    return next(e for e in root.iter() if e.get("id") == spec)


def run_of(start, other, parents):
    parent = parents[start]
    kids = list(parent)
    i = kids.index(start)
    stop = len(kids)
    if other in kids and kids.index(other) > i:
        stop = kids.index(other)
    return kids[i:stop]


def describe(nodes):
    counts = Counter()
    empty = 0
    labels = []
    for n in nodes:
        for e in n.iter():
            if e.tag in TAGS:
                counts[e.tag] += 1
            if e.tag == "para" and not "".join(e.itertext()).strip():
                empty += 1
        lab = n.findtext("label")
        if lab is not None:
            labels.append(f"{n.tag} {lab}")
    return {"counts": dict(counts), "empty_paras": empty, "top_labels": labels[:12],
            "lang": nodes[0].get(LANG) if nodes else None, "first_tags": [n.tag for n in nodes[:6]]}


out = []
for rec in recs:
    path = corpus / rec["file"]
    root = ET.parse(path).getroot()
    serial = {i: e for i, e in enumerate(root.iter(), 1)}
    parents = {c: p for p in root.iter() for c in p}
    a = locate(root, rec["starts"][0], serial)
    b = locate(root, rec["starts"][1], serial)
    ra, rb = run_of(a, b, parents), run_of(b, a, parents)
    da, db = describe(ra), describe(rb)
    entry = {"work": rec["work"], "title": rec["title"], "category": rec["difference"]["category"],
             "astra_path": rec["difference"]["path"], "astra_mi": rec["mi_counts"], "astra_en": rec["en_counts"],
             "run1": da, "run2": db, "claude_ingest": "refused" if path.name in refused else "normalized"}
    out.append(entry)
    print("==", rec["work"], rec["title"], "|", rec["difference"]["category"], rec["difference"]["path"],
          "| ingest:", entry["claude_ingest"])
    print("   astra mi", rec["mi_counts"])
    print("   run1    ", da["counts"], "empty", da["empty_paras"], "lang", da["lang"], da["first_tags"][:3], da["top_labels"][:10])
    print("   astra en", rec["en_counts"])
    print("   run2    ", db["counts"], "empty", db["empty_paras"], "lang", db["lang"], db["first_tags"][:3], db["top_labels"][:10])
Path(sys.argv[4]).write_text(json.dumps(out, indent=1, ensure_ascii=False))
