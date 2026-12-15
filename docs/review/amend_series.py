"""Queue 06 item 5: every history-note amendment link in the raw corpus XML, by identifier series, beside the pipeline's count.

Review evidence for `docs/PILOT-claude.md`, queue 06 item 5. AUDIT-6 made
its own pass over all 8,890 files: 176,390 amending-provision links; Act
identifiers 144,102 (138,579 match the holder, 42 mismatch, 5,481
nowhere); SR 9,490; LI 9,991 (9,794 match, 4 mismatch); SL 11,210 (11,182
match, 7 mismatch, 21 nowhere); 1,375 with no identifier and 222 with
several. This script makes the same kind of pass, so the two can be set
side by side, and then says which links the pipeline's report reads.

The raw pass: every `amending-provision` with an href inside a
`history-note`, in every file (SR 2016/225, which the parser refuses,
included). The note's identifiers are read with the parser's own
`note_identifiers`, so "(1996 No 1 (P))" is the private Act. The target
id's holders are every corpus file that carries it, in any role
(`CorpusIds.holders`). A link whose note has one identifier is:

- ``match``: a holder is the named work;
- ``format variant``: the one holder is the secondary legislation of the
  Act-form number in a note of secondary legislation (``act_form_variant``);
- ``mismatch``: there are holders and none is the named work;
- ``nowhere``: no corpus file carries the id.

A note that writes the same identifier twice ("(1988 No 48)" twice) names
one instrument here, as in the parser; those notes and their links are
listed (``one_identifier_written_twice``), because a reader that counts
each written identifier puts them under "several".

What the report reads: the amendment check reads the parser's
amending-provision references whose block is "history". Each raw link is
given the parser's block by walking its file with the parser's own
`apply_block` (the outermost non-host element sets the block: a history
note inside an amendment schedule is "schedule-amendments"). The walk also
finds the links outside any history note that the parser files under
"history" (``amends-note`` and the like). Check: per parsed file, the
walk's count of history-block links equals the normalized JSON's.

usage (repo root), offline:
  python3 docs/review/amend_series.py C IDS.json.gz NORM OUT.json

C is the corpus XML folder, IDS the corpus index (`tools/corpus_index.py`),
NORM the normalized corpus (`tools/ingest.py C --recursive --classification
pco -o NORM`). OUT holds counts, ids and file names only, no XML.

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

from nzlaw.corpus import (CorpusIds, act_form_variant, identifier_series, identifier_work_id,  # noqa: E402
                          normal_work_id, work_id_of)
from nzlaw.ingest import iter_xml_files  # noqa: E402
from nzlaw.parse_xml import (LOCAL_PRIVATE_IDENTIFIER, SR_IDENTIFIER, YEAR_NUMBER, State,  # noqa: E402
                             UnknownMarkup, apply_block, local, note_identifiers)

OUTCOMES = ("match", "format variant", "mismatch", "nowhere")
REFUSED = "file refused by the parser"


def written(text: str) -> list[str]:
    """Every identifier as written in a note, repeats kept ("(1988 No 48)"
    twice). `note_identifiers` keeps one of each, so a note that gives the
    same identifier twice names one instrument."""

    return [m.group(0) for rx in (YEAR_NUMBER, LOCAL_PRIVATE_IDENTIFIER, SR_IDENTIFIER) for m in rx.finditer(text)]


def links_with_blocks(root: ET.Element) -> list[tuple[ET.Element, ET.Element | None, str, str]]:
    """Every amending-provision with an href, in document order: the
    element, its history note (None outside one), the parser's block there
    and the tag of the element that opened that block."""

    out = []
    stack = [(root, State(), None, "")]
    while stack:
        el, state, note, opener = stack.pop()
        tag = local(el.tag)
        try:
            inner = apply_block(el, state)
        except UnknownMarkup:
            inner = State(host=False, block="markup the parser refuses")
        if state.host and not inner.host:
            opener = tag
        if tag == "history-note":
            note = el
        if tag == "amending-provision" and el.get("href"):
            out.append((el, note, inner.block, opener))
        stack.extend((child, inner, note, opener) for child in reversed(list(el)))
    return out


def main(corpus: str, ids: str, norm: str, out: str) -> None:
    index = CorpusIds.load(Path(ids))
    # The parser's side first: per parsed file, its history-block
    # amending-provision references (what the amendment check reads).
    kept: dict[str, int] = {}
    for path in sorted(Path(norm).glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        kept[Path(document["source_path"]).name] = sum(
            1 for ref in document["refs"]
            if ref["kind"] == "amending-provision" and ref.get("href") and ref.get("block") == "history")
    files = iter_xml_files([Path(corpus)], recursive=True)
    by_series: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    read_by_series: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    notes = collections.Counter()
    blocks = collections.Counter()
    outside = collections.Counter()
    outside_files = collections.Counter()
    walk_differs = {}
    links = 0
    listed = []
    twice = []
    for path in files:
        tree = ET.parse(path).getroot()
        work = normal_work_id(work_id_of(path))
        parsed = path.name in kept
        found_of: dict[int, list[str]] = {}
        twice_of: dict[int, dict] = {}
        for note in tree.iter():
            if local(note.tag) != "history-note":
                continue
            text = " ".join("".join(note.itertext()).split())
            found = found_of[id(note)] = note_identifiers(text)
            notes["no identifier" if not found else "one identifier" if len(found) == 1 else "several"] += 1
            hrefs = [el for el in note.iter() if local(el.tag) == "amending-provision" and el.get("href")]
            if len(found) == 1 and hrefs and len(written(text)) > 1:
                twice_of[id(note)] = {"file": path.name, "note_id": note.get("id"), "identifier": found[0],
                                      "written": written(text), "links": len(hrefs), "outcomes": []}
                twice.append(twice_of[id(note)])
        history_block = 0
        for el, note, block, opener in links_with_blocks(tree):
            history_block += block == "history"
            read = parsed and block == "history"
            if note is None:
                if read:
                    outside[opener] += 1
                    outside_files[path.name] += 1
                continue
            links += 1
            blocks[block if parsed else REFUSED] += 1
            found = found_of[id(note)]
            if len(found) != 1:
                key = "no identifier" if not found else "several"
                by_series[key]["links"] += 1
                if read:
                    read_by_series[key]["links"] += 1
                continue
            href = el.get("href")
            series = identifier_series(found[0])
            named = identifier_work_id(found[0])
            holders = sorted({normal_work_id(holder["work_id"]) for holder in index.holders(href)})
            if not holders:
                outcome = "nowhere"
            elif named in holders:
                outcome = "match"
            elif len(holders) == 1 and act_form_variant(found[0], holders[0], work):
                outcome = "format variant"
            else:
                outcome = "mismatch"
            by_series[series]["links"] += 1
            by_series[series][outcome] += 1
            if read:
                read_by_series[series]["links"] += 1
                read_by_series[series][outcome] += 1
            if id(note) in twice_of:
                twice_of[id(note)]["outcomes"].append(outcome)
            if outcome in {"format variant", "mismatch"} and series in {"Act", "Act (L)", "Act (P)"}:
                listed.append({"file": path.name, "note_id": note.get("id"), "target_id": href,
                               "identifier": found[0], "holders": holders, "outcome": outcome,
                               "read_by_the_report": read})
        if parsed and history_block != kept[path.name]:
            walk_differs[path.name] = {"walk": history_block, "parser": kept[path.name]}

    def table(counts: dict) -> dict:
        return {series: {key: c.get(key, 0) for key in ("links",) + OUTCOMES} for series, c in sorted(counts.items())}

    reads = sum(c["links"] for c in read_by_series.values())
    result = {
        "note": "Structural checks of published text, not legal advice. Counts, ids and file names; no XML.",
        "files": len(files),
        "links": links,
        "notes": dict(notes),
        "by_series": table(by_series),
        "act_form_mismatches_and_variants": listed,
        "one_identifier_written_twice": {"links": sum(row["links"] for row in twice), "rows": twice},
        "history_note_links_by_parser_block": dict(blocks.most_common()),
        "the_report_reads": {
            "links": reads + sum(outside.values()),
            "in_history_notes": reads,
            "outside_history_notes_by_opening_tag": dict(outside.most_common()),
            "outside_history_notes_by_file": dict(sorted(outside_files.items())),
            "in_history_notes_by_series": table(read_by_series),
        },
        "walk_check": {"parsed_files": len(kept), "files_whose_history_block_count_differs": walk_differs},
    }
    Path(out).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"files {len(files)}, links {links}, notes {dict(notes)}")
    for series, counts in result["by_series"].items():
        print(f"  {series:14} {counts}")
    print("history-note links by the parser's block:", result["history_note_links_by_parser_block"])
    print(f"the report reads {result['the_report_reads']['links']}: {reads} in history notes, "
          f"{dict(outside.most_common())} outside them, in {len(outside_files)} files")
    for series, counts in result["the_report_reads"]["in_history_notes_by_series"].items():
        print(f"  read {series:9} {counts}")
    print(f"walk check: {len(kept)} parsed files, {len(walk_differs)} differ", list(walk_differs.items())[:5])
    print(f"one identifier written twice: {sum(row['links'] for row in twice)} links:",
          [(row["file"][:24], row["note_id"], row["identifier"], row["outcomes"]) for row in twice])
    for row in listed:
        if row["outcome"] == "format variant" or row["identifier"].endswith(("(P)", "(L)")):
            print(f"  {row['outcome']}: {row['file']} {row['note_id']} {row['target_id']} {row['identifier']} "
                  f"-> {row['holders']} (read: {row['read_by_the_report']})")


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
