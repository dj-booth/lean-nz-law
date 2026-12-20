"""Hand-check AUDIT-5 item 6's amendment-chain findings against the raw XML.

Picks 20 findings from a report: within each check, in a fixed order
(instrument id, holder path, note id), evenly spaced rows. For each, it
re-reads the instrument's PCO XML directly, without the parser, and
records what the check rests on:

- the history note's text, found by its id (for not-monotone, each note);
- the holder provision's `deletion-status`, and its ancestors' (tag, label,
  `deletion-status`); a holder with no id is found by its label path;
- assent and signature: the amending instrument's root `date.assent` or
  `date.signed`, read from its own XML file (found by work id through the
  corpus index's file list, not its dates);
- after-version: the instrument's root `date.as.at`;
- commencement: the note's `amendment-date` element text, if any;
- deleted-unrecorded: every history note on the holder and on the
  elements above it;
- deletion-live and deletion-missing: the labels of the holder's labelled
  descendants with their `deletion-status`.

ElementTree drops processing instructions, so no Arbortext attributes are
read or written. Writes JSON, one record per finding: the finding and the
XML evidence. The verdicts are in docs/PILOT-claude.md ("Queue 05 item 6").

usage: chain_handcheck.py REPORT_JSON CORPUS_XML CORPUS_INDEX -o OUT_JSON
"""
import argparse
import gzip
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# (check, which rows, how many): 20 in all.
PLAN = (
    ("assent", "all", 3),
    ("signature", "all", 2),
    ("commencement", "all", 2),
    ("after-version", "not editorial", 2),
    ("after-version", "editorial", 1),
    ("deleted-unrecorded", "no note above", 2),
    ("deleted-unrecorded", "notes above", 2),
    ("deletion-live", "all", 2),
    ("deletion-missing", "all", 2),
    ("not-monotone", "all", 2),
)
LABELLED = {"prov", "subprov", "label-para", "para", "schedule", "part", "subpart"}


def text(el) -> str:
    return " ".join("".join(el.itertext()).split())


def own_label(el) -> str:
    label = el.find("label")
    return text(label) if label is not None else ""


def plain(label: str) -> str:
    return label[1:-1] if label.startswith("(") and label.endswith(")") else label


def find_by_path(root, by_id: dict, holder_path: str):
    """A provision with no id, found by its context and label path: the
    first element in document order, under the one before it, whose label
    is the next label ("body:98/1/b": section 98, its (1), then (b))."""

    ctx, _, path = holder_path.partition(":")
    if ctx == "body":
        scope = root.find(".//body")
    elif ctx.startswith("sch#"):
        scope = by_id.get(ctx[4:])
    else:
        scope = next((el for el in root.iter("schedule") if own_label(el).replace(" ", "") == ctx[3:]), None)
    for label in [plain(item) for item in path.split("/")] if path else []:
        if scope is None:
            return None
        scope = next((el for el in scope.iter() if el is not scope and el.tag in {"prov", "subprov", "label-para"}
                      and plain(own_label(el)) == label), None)
    return scope


def wanted(row: dict, which: str) -> bool:
    if which == "all":
        return True
    if which == "editorial":
        return (row.get("operation") or "").startswith("editorial")
    if which == "not editorial":
        return not (row.get("operation") or "").startswith("editorial")
    if which == "no note above":
        return row.get("notes_above") == 0
    if which == "notes above":
        return bool(row.get("notes_above"))
    raise ValueError(which)


def pick(rows: list[dict], count: int) -> list[dict]:
    rows = sorted(rows, key=lambda row: (row["instrument_id"], row["holder_path"], row.get("note_id") or ""))
    return [rows[index * len(rows) // count] for index in range(min(count, len(rows)))]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("report")
    parser.add_argument("corpus_xml")
    parser.add_argument("corpus_index")
    parser.add_argument("-o", "--out", required=True)
    args = parser.parse_args()
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    index = json.load(gzip.open(args.corpus_index, "rt", encoding="utf-8"))
    by_work, by_root = {}, {}
    for entry in index["files"]:
        if entry.get("parsed"):
            by_work.setdefault(entry["work_id"], entry)
            by_root.setdefault(entry["root_id"], []).append(entry)
    rows = report["amendment_chain_findings"]
    chosen = []
    for check, which, count in PLAN:
        chosen.extend((check, which, row) for row in pick([row for row in rows if row["check"] == check
                                                           and wanted(row, which)], count))
    out = []
    for check, which, row in chosen:
        # The report's instrument id is the root id of the one parsed file.
        entry, = by_root[row["instrument_id"]]
        tree = ET.parse(Path(args.corpus_xml) / entry["path"])
        root = tree.getroot()
        parents = {child: parent for parent in root.iter() for child in parent}
        by_id = {el.get("id"): el for el in root.iter() if el.get("id")}
        evidence = {"xml_file": entry["path"], "root_date_as_at": root.get("date.as.at")}
        holder = by_id.get(row.get("holder_id") or "")
        evidence["holder_found_by"] = "id" if holder is not None else None
        if holder is None:
            holder = find_by_path(root, by_id, row["holder_path"])
            evidence["holder_found_by"] = "label path" if holder is not None else "not found"
        if holder is not None:
            chain = []
            el = holder
            while el is not None:
                if el.tag in LABELLED or el is holder:
                    chain.append({"tag": el.tag, "label": own_label(el), "deletion_status": el.get("deletion-status")})
                el = parents.get(el)
            evidence["holder_and_above"] = list(reversed(chain))
        note_ids = [row["note_id"]] if row.get("note_id") else [item["note_id"] for item in row.get("notes") or []]
        evidence["notes"] = []
        for note_id in note_ids:
            note = by_id.get(note_id)
            if note is None:
                evidence["notes"].append({"id": note_id, "found": False})
                continue
            date = note.find(".//amendment-date")
            evidence["notes"].append({"id": note_id, "found": True, "text": text(note),
                                      "amendment_date": text(date) if date is not None else None})
        if check in ("assent", "signature"):
            amending = by_work.get(row["amending_work_id"])
            amending_root = ET.parse(Path(args.corpus_xml) / amending["path"]).getroot()
            attribute = "date.assent" if check == "assent" else "date.signed"
            evidence["amending_xml_file"] = amending["path"]
            evidence["amending_" + attribute] = amending_root.get(attribute)
            evidence["amending_title"] = text(amending_root.find(".//title")) if amending_root.find(".//title") is not None else None
        if check == "deleted-unrecorded" and holder is not None:
            above = []
            el = holder
            while el is not None:
                for history in el.findall("./notes/history") + el.findall("./history"):
                    above.extend(text(note) for note in history.iter("history-note"))
                el = parents.get(el)
            evidence["notes_on_holder_and_above"] = above
        if check in ("deletion-live", "deletion-missing") and holder is not None:
            descendants = []
            for el in holder.iter():
                if el is not holder and el.tag in LABELLED and own_label(el):
                    descendants.append({"tag": el.tag, "label": own_label(el),
                                        "deletion_status": el.get("deletion-status")})
            evidence["labelled_descendants"] = descendants
        out.append({"check": check, "selection": which, "finding": row, "xml": evidence})
    summary = {check: len([row for row in rows if row["check"] == check])
               for check in sorted({row["check"] for row in rows})}
    Path(args.out).write_text(json.dumps({"findings_by_check": summary, "plan": PLAN, "checked": out}, indent=1,
                                         ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(out)} findings written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
