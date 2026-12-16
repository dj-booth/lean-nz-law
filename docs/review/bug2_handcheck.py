"""Hand-check rows that the bug 2 fix brought, and the Cook Islands note, against the raw XML.

Queue 09 item 1's bug 2 fix (21a335e, finished in f48ea59) reads every
amendment date and every event of a history note. Queue 10 item 1 asks for
three of the assent rows it brought, the deletion-missing row it brought and
the Cook Islands note DLM316987 to be checked against the XML. For each note
id this script re-reads the instrument's PCO XML with ElementTree, not with
the parser, and records:

- the note's text, and its marked-up parts in document order: each
  amended-provision, amending-operation, amendment-date, amending-leg and
  amending-provision (with its href, and the corpus files that hold that
  id, from the index);
- each "(YYYY No N)" in the text, and the root ``date.assent`` and title of
  the Act it names, read from that Act's own XML file (found by work id in
  the corpus index), or "not in the corpus";
- the holder (the nearest prov above the note): its label and
  ``deletion-status``, with the labels and statuses of the elements above
  it, and every subprov and label-para inside it, with its label (empty when
  unlabelled) and ``deletion-status``;
- the chain rows with this note id, and the rows on its holder that name no
  note (deleted-unrecorded); none for a note that gives no row.

The verdicts are in docs/PILOT-claude.md (queue 09 item 1, bug 2). Reads
local files only. Structural checks only, not legal advice.

usage: bug2_handcheck.py CHAIN_ROWS CORPUS_XML CORPUS_INDEX -o OUT_JSON [NOTE_ID ...]

CHAIN_ROWS is results/corpus/amendment-chain-findings.jsonl.gz, or a
report.json. With no NOTE_ID, the five notes of queue 10 item 1 are checked.
"""
import argparse
import gzip
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# Three of the seven assent rows bug 2 brought (each an event of a note with
# several events, compared with its own Act), the deletion-missing row it
# brought, and the Cook Islands note, which gives no row either way.
DEFAULT = (
    ("DLM392072", "assent row: Government Superannuation Fund Amendment Act 1969 s 2, event 1"),
    ("DLM392305", "assent row: Government Superannuation Fund Amendment Act 1969 s 7, event 1 of 5"),
    ("DLM144651", "assent row: Industrial and Provident Societies Act 1908 s 20, event 3"),
    ("DLM334209", "deletion-missing row: University of Otago Amendment Act 1961 s 2"),
    ("DLM316987", "Cook Islands note, no row either way"),
)
MARKED = ("amended-provision", "amending-operation", "amendment-date", "amending-leg", "amending-provision")
INSIDE = ("subprov", "label-para")
IDENTIFIER = re.compile(r"\((\d{4}) No (\d+)\)")


def text(el) -> str:
    return " ".join("".join(el.itertext()).split())


def own_label(el) -> str:
    label = el.find("label")
    return text(label) if label is not None else ""


def chain_rows(path: Path) -> list[dict]:
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return [json.loads(line) for line in handle]
    return json.loads(path.read_text(encoding="utf-8"))["amendment_chain_findings"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("chain_rows", type=Path)
    parser.add_argument("corpus_xml", type=Path)
    parser.add_argument("corpus_index", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument("notes", nargs="*")
    args = parser.parse_args()
    wanted = [(note_id, "") for note_id in args.notes] or list(DEFAULT)
    rows = chain_rows(args.chain_rows)
    with gzip.open(args.corpus_index, "rt", encoding="utf-8") as handle:
        index = json.load(handle)
    files = index["files"]
    by_work = {}
    for entry in files:
        by_work.setdefault(entry["work_id"], entry)

    def act_dates(work_id: str) -> dict:
        entry = by_work.get(work_id)
        if entry is None:
            return {"work_id": work_id, "in_corpus": False}
        root = ET.parse(args.corpus_xml / entry["path"]).getroot()
        title = root.find(".//title")
        return {"work_id": work_id, "in_corpus": True, "xml_file": entry["path"],
                "title": text(title) if title is not None else None, "date.assent": root.get("date.assent")}

    def held_by(ident: str) -> list[dict]:
        """The corpus files holding an id, from the index: work id, element,
        class and status (an amending-provision link's holders)."""

        packed = index["ids"].get(ident) or []
        packed = [packed] if isinstance(packed, str) else packed
        return [dict(zip(("work_id", "element", "class", "status"),
                         (files[int(item.split("\t")[0])]["work_id"], *item.split("\t")[1:])))
                for item in packed]

    out = []
    for note_id, why in wanted:
        record = {"note_id": note_id, "why": why}
        holders = index["ids"].get(note_id)
        if holders is None:
            record["found"] = False
            out.append(record)
            continue
        # A "file index, kind, class, status" string, or a list of them for
        # an id more than one file holds; the note's file is the one whose
        # entry says history-note.
        packed = [holders] if isinstance(holders, str) else holders
        numbers = [int(item.split("\t")[0]) for item in packed if item.split("\t")[1] == "history-note"]
        record["files_holding_the_id"] = len(packed)
        entry = files[numbers[0]]
        root = ET.parse(args.corpus_xml / entry["path"]).getroot()
        parents = {child: parent for parent in root.iter() for child in parent}
        note = next(el for el in root.iter("history-note") if el.get("id") == note_id)
        record.update(found=True, xml_file=entry["path"], instrument_root=root.get("id"),
                      instrument_title=text(root.find(".//title")), note_text=text(note),
                      marked=[{"tag": el.tag, "text": text(el),
                               **({"href": el.get("href"), "href_held_by": held_by(el.get("href"))}
                                  if el.get("href") else {})}
                              for el in note.iter() if el.tag in MARKED])
        record["identifiers"] = []
        for year, num in IDENTIFIER.findall(text(note)):
            record["identifiers"].append({"identifier": f"{year} No {num}", **act_dates(f"act_public_{year}_{num}")})
        holder = parents.get(note)
        while holder is not None and holder.tag != "prov":
            holder = parents.get(holder)
        if holder is not None:
            above = []
            el = parents.get(holder)
            while el is not None:
                if own_label(el) or el.get("deletion-status"):
                    above.append({"tag": el.tag, "label": own_label(el), "deletion_status": el.get("deletion-status")})
                el = parents.get(el)
            record["holder"] = {"id": holder.get("id"), "label": own_label(holder),
                                "deletion_status": holder.get("deletion-status"), "above": list(reversed(above)),
                                "inside": [{"tag": el.tag, "label": own_label(el),
                                            "deletion_status": el.get("deletion-status")}
                                           for el in holder.iter() if el.tag in INSIDE]}
        # The note's own rows, and the holder's rows that name no note
        # (deleted-unrecorded is a row on the provision).
        holder_id = holder.get("id") if holder is not None else None
        record["rows"] = [row for row in rows if row.get("note_id") == note_id
                          or (row.get("note_id") is None and holder_id is not None
                              and row.get("instrument_id") == root.get("id") and row.get("holder_id") == holder_id)]
        out.append(record)
    args.out.write_text(json.dumps({"notice": "Structural checks only, not legal advice.", "checked": out},
                                   indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(out)} notes written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
