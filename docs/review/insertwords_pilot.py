"""Count references inside `<insertwords>` in a set of XML files.

Each XML reference is joined to the normalized reference at the same
document position (kind and href checked), then to the report's finding
rows. Counts host references inside `insertwords`, all and at live citing
sites, and the finding rows that cite from inside one. Backs the counts in
docs/review/ASTRA-8600dd4.md.

usage: insertwords_pilot.py <xml dir> <normalized dir> <report.json> <out.json>
"""
import collections
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from nzlaw.parse_xml import REFERENCE_KINDS, local  # noqa: E402

AMEND_OR_QUOTE = {"amend", "amend.in", "quote", "quote.in", "schedule.amendments", "schedule.amendments.group1",
                  "schedule.amendments.group2", "schedule.amendments.group3"}

xml_dir, norm_dir, report_path, out_path = map(Path, sys.argv[1:5])
norm = {}
for path in norm_dir.glob("*.json"):
    doc = json.loads(path.read_text(encoding="utf-8"))
    norm[Path(doc["source_path"]).name] = doc
report = json.loads(report_path.read_text(encoding="utf-8"))
rows_by_ref = collections.defaultdict(list)
for name in ("dangling_refs", "repealed_provision_refs", "expired_provision_refs", "type_mismatch_refs",
             "external_unverified_refs", "repealed_instrument_refs"):
    for row in report[name]:
        rows_by_ref[(row["instrument_id"], row["ref_index"])].append(f"{name}/{row['scope']}")

insert_total = insert_embedded = 0
host_in_insert = collections.Counter()
host_in_insert_live = collections.Counter()
findings_in_insert = collections.Counter()
examples = []
for path in sorted(xml_dir.glob("*.xml")):
    root = ET.parse(path).getroot()
    doc = norm[path.name]
    refs = doc["refs"]
    order = []

    def rec(node, ancestors):
        global insert_total, insert_embedded
        tag = local(node.tag)
        if tag == "insertwords":
            insert_total += 1
            if any(a in AMEND_OR_QUOTE or (n.get("quote") or "0") not in ("0", "") for a, n in ancestors):
                insert_embedded += 1
        if tag in REFERENCE_KINDS:
            order.append((tag, node.get("href") or "", any(a == "insertwords" for a, _ in ancestors)))
        for child in node:
            rec(child, ancestors + [(tag, node)])

    rec(root, [])
    assert len(order) == len(refs), (path.name, len(order), len(refs))
    for index, ((tag, href, inside), ref) in enumerate(zip(order, refs)):
        assert tag == ref["kind"] and href == ref["href"], (path.name, index)
        if inside and ref["host"]:
            host_in_insert[tag] += 1
            if ref.get("site_status", "live") == "live":
                host_in_insert_live[tag] += 1
            for name in rows_by_ref.get((doc["id"], index), []):
                findings_in_insert[name] += 1
            if len(examples) < 6 and tag in {"intref", "extref", "leg-title"}:
                examples.append({"file": path.name, "ref_index": index, "kind": tag, "href": href,
                                 "site": ref["site"], "text": ref["text"][:80]})
result = {
    "insertwords_elements": insert_total,
    "insertwords_inside_amend_or_quote": insert_embedded,
    "host_refs_inside_insertwords": dict(host_in_insert),
    "host_refs_inside_insertwords_live_site": dict(host_in_insert_live),
    "finding_rows_citing_from_insertwords": dict(findings_in_insert),
    "examples": examples,
}
out_path.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=1))
