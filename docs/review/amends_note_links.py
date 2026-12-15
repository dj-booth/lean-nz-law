"""Queue 09 item 3: the amending-provision links outside every history note, read in the XML.

Review evidence for `docs/PILOT-claude.md`, "Queue 09 (AUDIT-7) item 3".
Queue 06 item 5 found that the amendment check (`amendment_links` in
`tools/nzlaw/faults.py`) read 24 links that are in no history note
(`results/review/amend-series.json`, `the_report_reads`). AUDIT-7 asks for
them to be listed with what was read and what the XML says.

Each is an `amending-provision` inside an `amends-note`: the note PCO puts on
an amending Act or regulation that says what it amends (`amends-affect`, a
citation of the amended enactment) and when it took effect
(`amends-effective`). The parser files `notes` and `amends-note` under the
history block, so the link was read as a history note's amending-provision
link: the provision that amended this one. It is the reverse: the
enactment this one amends.

For each such link this lists:

- the file, its work and title, and where the link sits (the nearest
  labelled ancestor, or the root);
- the ids of the enclosing `amends-note` and `notes` (PCO gives none to most);
- what the XML says: the `amends-effective` and `amends-affect` text;
- what the pipeline read, from the normalized JSON (NORM): the reference's
  block, the note identifiers it was given, whether it is marked as in a
  history note (`in_history_note`, queue 09 item 3), and the corpus files
  that hold the linked id (the corpus index).

The raw pass reads every corpus file holding an `amends-note`. A link
counts if it has an href, sits under `notes`, and has no `history-note`
ancestor.

usage (repo root), offline:
  python3 docs/review/amends_note_links.py C IDS.json.gz NORM OUT.json

C is the corpus XML folder, IDS the corpus index (`tools/corpus_index.py`),
NORM the normalized corpus (`tools/ingest.py`). OUT holds names, ids and at
most 160 characters of each note's text, no XML.

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.corpus import CorpusIds, normal_work_id, work_id_of  # noqa: E402
from nzlaw.ingest import iter_xml_files  # noqa: E402
from nzlaw.parse_xml import local  # noqa: E402


def words(element: ET.Element | None, limit: int = 160) -> str | None:
    if element is None:
        return None
    return " ".join("".join(element.itertext()).split())[:limit]


def fields(element: ET.Element | None, limit: int = 160) -> str | None:
    """Text with its parts kept apart ("OIC SR 2011/194 2011-07-01"), for
    the structured parts of an amends-note."""

    if element is None:
        return None
    return " ".join(" ".join(text.split()) for text in element.itertext() if text.strip())[:limit]


def label_of(element: ET.Element) -> str | None:
    for child in element:
        if local(child.tag) == "label":
            text = " ".join("".join(child.itertext()).split())
            return text or None
    return None


def links_in_amends_notes(root: ET.Element) -> list[dict]:
    parent = {child: node for node in root.iter() for child in node}
    found = []
    for el in root.iter():
        if local(el.tag) != "amending-provision" or not el.get("href"):
            continue
        chain = []
        node = el
        while node in parent:
            node = parent[node]
            chain.append(node)
        tags = [local(node.tag) for node in chain]
        if "history-note" in tags or "notes" not in tags:
            continue
        note = next((node for node in chain if local(node.tag) == "amends-note"), None)
        notes = next(node for node in chain if local(node.tag) == "notes")
        holder = next((node for node in chain if label_of(node) is not None), None)
        effective = affect = None
        if note is not None:
            effective = next((child for child in note if local(child.tag) == "amends-effective"), None)
            affect = next((child for child in note if local(child.tag) == "amends-affect"), None)
        found.append({
            "href": el.get("href"),
            "link_text": words(el, 80),
            "inside": tags[: tags.index("notes") + 1],
            "amends_note_id": None if note is None else note.get("id"),
            "notes_id": notes.get("id"),
            "where": ({"tag": local(holder.tag), "id": holder.get("id"), "label": label_of(holder)}
                      if holder is not None else {"tag": local(root.tag), "id": root.get("id"), "label": None}),
            "xml_says": {"amends_effective": fields(effective), "amends_affect": fields(affect)},
        })
    return found


def main(corpus: str, ids: str, norm: str, out: str) -> None:
    index = CorpusIds.load(Path(ids))
    # The parser's reading, by file name: every amending-provision reference
    # with its block and note identifiers.
    read: dict[str, dict[str, list[dict]]] = {}
    titles: dict[str, str] = {}
    for path in sorted(Path(norm).glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        name = Path(document["source_path"]).name
        titles[name] = document["title"]
        by_href: dict[str, list[dict]] = collections.defaultdict(list)
        for ref in document["refs"]:
            if ref["kind"] == "amending-provision" and ref.get("href"):
                by_href[ref["href"]].append(ref)
        read[name] = by_href
    rows = []
    for path in iter_xml_files([Path(corpus)], recursive=True):
        if b"amends-note" not in path.read_bytes():
            continue
        for link in links_in_amends_notes(ET.parse(path).getroot()):
            refs = [ref for ref in read.get(path.name, {}).get(link["href"], [])
                    if ref.get("block") == "history" and not ref.get("note_identifiers")]
            holders = index.holders(link["href"])
            rows.append({
                "file": path.name,
                "work": normal_work_id(work_id_of(path)),
                "title": titles.get(path.name),
                **link,
                "read_as": {
                    "references": len(refs),
                    "block": sorted({ref.get("block") for ref in refs}),
                    "note_identifiers": sorted({tuple(ref.get("note_identifiers") or []) for ref in refs}),
                    "in_history_note": sorted({str(ref.get("in_history_note", "not recorded")) for ref in refs}),
                    "target_held_by": [{"work_id": normal_work_id(holder["work_id"]), "title": holder["title"],
                                        "kind": holder["kind"], "class": holder["class"]} for holder in holders],
                },
            })
    out_data = {
        "note": "Structural checks of published text, not legal advice. Names, ids and at most 160 characters "
                "of each note's text; no XML.",
        "links": len(rows),
        "files": len({row["file"] for row in rows}),
        "inside": dict(collections.Counter("/".join(reversed(row["inside"])) for row in rows)),
        "read_as_history_links": sum(row["read_as"]["references"] > 0 for row in rows),
        "marked_in_a_history_note": dict(collections.Counter(
            "/".join(row["read_as"]["in_history_note"]) for row in rows)),
        "rows": rows,
    }
    Path(out).write_text(json.dumps(out_data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in out_data.items() if key != "rows"}, ensure_ascii=False, indent=1))
    for row in rows:
        print(f"  {row['file']}  {row['where']['tag']} {row['where']['label'] or ''}  {row['href']}"
              f"  affect: {row['xml_says']['amends_affect']}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
