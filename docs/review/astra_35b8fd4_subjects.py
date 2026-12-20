"""Astra's E3 reading of chosen notes and elements, from Astra's code at 35b8fd4 (AUDIT-5 item 8).

usage (run isolated, so Astra's tools/nzlaw is the one imported):
  python3 -I docs/review/astra_35b8fd4_subjects.py ASTRA_TREE CORPUS REQUEST_JSON OUT_JSON

ASTRA_TREE is `git archive 35b8fd4`, unpacked (docs/review/astra_35b8fd4_checks.py
makes it). REQUEST_JSON maps a corpus-relative XML path to
{"notes": [note ids], "elements": [element ids]}. Each file is parsed and
given, unchanged, to Astra's `scan` (tools/verify/timeline.py), the
function behind E3's rows and its reverse screen. For each requested note:
the operation, its dates (Astra's `note_dates`) and the single date E3
uses, chronology class, deletion status and the deletion
subject Astra resolved (id, tag, deletion-status). For each requested
element: whether Astra counts it as directly marked deleted (its own
condition, checked against `scan`'s count), whether it is in the unmatched
list, and every note whose deletion subject it is. Text is limited to
labels; no attribute other than id, tag and deletion-status is copied.
Structural checks only, never legal advice.
"""

import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET


def main():
    tree, corpus, request, out = map(Path, sys.argv[1:5])
    sys.path.insert(0, str(tree / "tools"))
    from nzlaw.amend import note_dates, text_parent
    from verify.links import DELETED, walk
    from verify.timeline import SUBJECTS, scan

    def element(node):
        if node is None:
            return None
        return {"id": node.get("id"), "tag": node.tag, "deletion_status": node.get("deletion-status"),
                "label": text_parent(node)}

    result = {}
    for rel, asks in sorted(json.loads(request.read_text(encoding="utf-8")).items()):
        root = ET.parse(corpus / rel).getroot()
        events, _, unlinked, marked_count = scan(root)
        marked = [node.get("id") for node, _, _, _, _, block in walk(root, SUBJECTS)
                  if node.get("deletion-status") in DELETED and not block]
        if len(marked) != marked_count:
            raise ValueError(f"{rel}: {len(marked)} marked here, {marked_count} in scan")
        unmatched = {node.get("id") for node, _ in unlinked}
        by_note = {event["note"]: event for event in events}
        notes = {}
        for note_id in asks.get("notes", []):
            event = by_note.get(note_id)
            notes[note_id] = None if event is None else {
                "operation": event["op"], "days": note_dates(event["node"]), "day": event["day"], "order": event["order"],
                "deletion": event["deletion"], "embedded": event["embedded"], "subject": element(event["subject"])}
        elements = {}
        for element_id in asks.get("elements", []):
            linked = [{"note": event["note"], "deletion": event["deletion"], "embedded": event["embedded"]}
                      for event in events
                      if event["subject"] is not None and event["subject"].get("id") == element_id]
            node = next((n for n, *_ in walk(root, SUBJECTS) if n.get("id") == element_id), None)
            elements[element_id] = {"element": element(node), "marked": element_id in marked,
                                    "unmatched": element_id in unmatched, "notes": linked}
        result[rel] = {"notes": notes, "elements": elements}
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
