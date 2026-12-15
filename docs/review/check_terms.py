"""Hand-check the defined-term link faults of one Act against its XML.

usage: check_terms.py ACT_XML REPORT_JSON [CORPUS_INDEX]

REPORT_JSON is a ``tools/report.py`` report that includes the Act. Prints:

1. the absent links (``reason`` "absent"), grouped by target id and link
   words, with every ``def-term`` in the Act that carries the same words
   (its id, its ``def-para`` and that definition's own or inherited
   ``deletion-status``), and, with CORPUS_INDEX, whether any corpus file
   carries the target id;
2. the first four distinct targets of "repealed definition" rows, with the
   deletion-status chain above each and any other def-term with the same
   words.

Backs the hand check in docs/PILOT-claude.md (AUDIT-3 item 5, corrected in
queue 05 item 0). Committed from work2/run5/check_terms.py, which printed
part 2 and the "unit trust" definitions only. Structural checks only, not
legal advice.
"""

import json
import sys
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.corpus import CorpusIds  # noqa: E402

xml_path, report_path = sys.argv[1], sys.argv[2]
index = CorpusIds.load(Path(sys.argv[3])) if len(sys.argv) > 3 else None
root = ET.parse(xml_path).getroot()
by_id = {el.get("id"): el for el in root.iter() if el.get("id")}
parents = {child: parent for parent in root.iter() for child in parent}


def words(el):
    return " ".join("".join(el.itertext()).split())


def deletion_chain(el):
    chain = []
    node = el
    while node is not None:
        if node.get("deletion-status"):
            chain.append(f"{node.tag}#{node.get('id')}={node.get('deletion-status')}")
        node = parents.get(node)
    return chain


def def_terms_with(text):
    found = []
    for el in root.iter("def-term"):
        if words(el) != text:
            continue
        dp = parents.get(el)
        while dp is not None and dp.tag != "def-para":
            dp = parents.get(dp)
        found.append({"def_term": el.get("id"), "def_para": dp.get("id") if dp is not None else None,
                      "deleted": deletion_chain(el)})
    return found


report = json.load(open(report_path))
rows = [row for row in report["defined_term_faults"] if row["instrument_id"] == root.get("id")]
print("defined-term faults in this Act:", len(rows), dict(Counter(row["reason"] for row in rows)))

print("\n1. absent links, by target id and words")
absent = Counter((row["target_id"], row["text"]) for row in rows if row["reason"] == "absent")
for (target, text), count in sorted(absent.items(), key=lambda item: (-item[1], item[0])):
    sites = sorted({row["site"] for row in rows if row["reason"] == "absent" and row["target_id"] == target})
    in_act = target in by_id
    in_corpus = (target in index) if index is not None else "not checked"
    print(f"  {count:3d} x {text!r} -> {target}; id in this Act: {in_act}; id in any corpus file: {in_corpus}")
    print(f"      sites: {', '.join(sites[:8])}{' ...' if len(sites) > 8 else ''}")
    for item in def_terms_with(text):
        print(f"      def-term {item['def_term']} in def-para {item['def_para']}, deleted: {item['deleted'] or 'no'}")

print("\n2. repealed-definition targets (first four)")
seen = set()
for row in rows:
    if row["reason"] != "repealed definition" or row["target_id"] in seen:
        continue
    seen.add(row["target_id"])
    target = by_id[row["target_id"]]
    same = [el.get("id") for el in root.iter("def-term") if words(el) == row["text"] and el.get("id") != row["target_id"]]
    print(" ", row["site"], "->", row["target_id"], target.tag, "|", row["text"], "|", deletion_chain(target), "|",
          words(target)[:90], "| other def-terms with these words:", same[:3])
    if len(seen) == 4:
        break
