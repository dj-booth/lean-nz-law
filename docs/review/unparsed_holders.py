"""Read the status of unverified references' targets in files the gate refuses.

Some of a report's unverified `extref` rows point into a corpus instrument
that is not loaded, at an element whose copy is in markup the fail-closed
parser refuses (holder class `unparsed`), so the report does not read the
element's status. This script reads it with a plain scan of the XML: the
element's own `deletion-status`, or the nearest ancestor's. Backs "a plain
scan of those 74 elements" in docs/PILOT-claude.md, AUDIT-4 item 7.

usage: unparsed_holders.py <report.json> <corpus xml dir>
Prints the status counts and up to ten rows that are not live.
"""
import collections
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

report = json.load(open(sys.argv[1], encoding="utf-8"))
corpus = Path(sys.argv[2])
rows = [row for row in report["external_unverified_refs"]
        if row["scope"] == "external" and (row.get("holder_element") or {}).get("class") == "unparsed"]
by_work = collections.defaultdict(list)
for row in rows:
    by_work[row["holder_work_id"]].append(row)
files = {}
for path in corpus.rglob("*.xml"):
    files.setdefault(path.name.split("_en_")[0], path)
statuses = collections.Counter()
examples = []
for work, items in sorted(by_work.items()):
    path = files.get(work)
    if path is None:
        statuses["file not found"] += len(items)
        continue
    tree = ET.parse(path)
    parent = {child: node for node in tree.iter() for child in node}
    by_id = {el.get("id"): el for el in tree.iter() if el.get("id")}
    for row in items:
        el = by_id.get(row["target_id"])
        if el is None:
            statuses["id not found"] += 1
            continue
        status, node = "live", el
        while node is not None:
            value = node.get("deletion-status")
            if value:
                status = value
                break
            node = parent.get(node)
        statuses[status] += 1
        if status != "live" and len(examples) < 10:
            examples.append((row["instrument_id"], row["site"], row["target_id"], work, el.tag, status))
print(len(rows), "rows;", dict(statuses))
for example in examples:
    print(example)
