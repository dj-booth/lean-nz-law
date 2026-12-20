"""Find provisions whose deletion is marked on their body, not on themselves (queue 09 item 1, bug 4).

Reads the corpus XML. For every ``prov`` element with no ``deletion-status``
of its own (and none on an ancestor), looks at the ``subprov`` children of
its ``prov.body``:

- ``single_unlabelled``: the body is exactly one ``subprov``, with an empty
  or missing label, that carries a deletion status (Income Tax Act 2007
  s MB 14: the section is unmarked, its one unlabelled subsection is
  ``repealed``). The parser gives such a record ``body_deletion_status``.
- ``all_labelled_deleted``: the body has subprovs, every one carries a
  deletion status, and at least one is labelled (each labelled subsection
  is a provision record with its own status; listed for comparison).

Each provision is listed with its file, id, label, the subprov statuses and
the ``prov.body`` children's tags. Backs the bug 4 counts in
docs/PILOT-claude.md.

usage: body_deletions.py CORPUS_XML_DIR [--json OUT.json]

Structural checks only, not legal advice.
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def label_of(el: ET.Element) -> str | None:
    for child in el:
        if local(child.tag) == "label":
            return " ".join("".join(child.itertext()).split())
    return None


def scan(path: Path) -> list[dict]:
    root = ET.parse(path).getroot()
    out = []

    def walk(el: ET.Element, deleted: bool) -> None:
        here = deleted or bool(el.get("deletion-status"))
        if local(el.tag) == "prov" and not here:
            body = next((child for child in el if local(child.tag) == "prov.body"), None)
            if body is not None:
                subs = [child for child in body if local(child.tag) == "subprov"]
                if subs and all(sub.get("deletion-status") for sub in subs):
                    labels = [label_of(sub) for sub in subs]
                    kind = ("single_unlabelled" if len(subs) == 1 and not labels[0] else
                            "all_labelled_deleted" if any(labels) else "several_unlabelled_deleted")
                    notes = [node for child in el if local(child.tag) == "notes"
                             for node in child.iter() if local(node.tag) == "history-note"]
                    out.append({"file": path.name, "kind": kind, "id": el.get("id"), "label": label_of(el),
                                "subprov_labels": labels,
                                "subprov_statuses": [sub.get("deletion-status") for sub in subs],
                                "subprov_text_chars": [len(" ".join("".join(sub.itertext()).split()))
                                                       for sub in subs],
                                "body_children": [local(child.tag) for child in body],
                                "notes": [{"id": note.get("id"),
                                           "text": " ".join("".join(note.itertext()).split())[:160]}
                                          for note in notes]})
        for child in el:
            walk(child, here)

    walk(root, False)
    return out


def main(argv: list[str]) -> int:
    out = None
    if "--json" in argv:
        at = argv.index("--json")
        out = Path(argv[at + 1])
        argv = argv[:at] + argv[at + 2:]
    files = sorted(Path(argv[0]).rglob("*.xml"))
    rows = []
    for path in files:
        rows.extend(scan(path))
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
    print(f"files {len(files)}; {counts}")
    for row in rows:
        if row["kind"] != "all_labelled_deleted":
            print(f"  {row['kind']}: {row['file']} {row['id']} {row['label']} {row['subprov_statuses']} "
                  f"{row['body_children']}")
    if out is not None:
        out.write_text(json.dumps({"files": len(files), "counts": counts, "rows": rows,
                                   "note": "Structural checks only, not legal advice."},
                                  ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
