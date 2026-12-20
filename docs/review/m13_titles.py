"""Measure the M13 title route over the corpus: what it names, and whether that is right.

Review evidence for queue 06 item 1 (AUDIT-6 discrepancy 1). 35e8ac5 named
the amending instrument of a history note with no identifier by the note's
one amending-leg title. Queue 05 item 5 (406377f) removed that route, and
queue 09 item 6 restored it, with AUDIT-6's rule below, as its own counted
category (`nzlaw.faults.note_names`; `title_route_links.py` sets the
report's links beside this script's rows). This script measures, over every
history note in the corpus XML, what the title route would name and whether
the link's target is in the instrument it names. Two title rules are
measured:

- `corpus titles` (35e8ac5's rule): the note's distinct, non-empty
  amending-leg texts are exactly one, and exactly one corpus file's work
  has that title (case, space and diacritics folded, `nzlaw.cite.fold`);
- `manifest titles` (AUDIT-6's rule): the same, against the titles of all
  35,913 manifest works, repealed ones included.

A note qualifies only if `note_identifiers` (the parser's reader for
"(2019 No 4)", "(SR 1999/238)", "(LI ...)", "(SL ...)") finds no identifier
in its text. Each `amending-provision` element with an href in a qualifying
note is one link. Its outcome, from the corpus index's host holders:

- `match`: the target's one host copy is in the named work;
- `nowhere`: no corpus file carries the target id;
- `mismatch`: the target's host copy is in another work;
- `no single host copy`: the id is carried only by non-host copies, or by
  several works.

Two narrower variants of the manifest rule are also counted, to place
AUDIT-6's own figure: the note has exactly one `amending-leg` element (not
one distinct text), and the title matches without folding (exact text).

usage (repo root), offline:
  python3 docs/review/m13_titles.py CORPUS_XML MANIFEST.jsonl IDS.json.gz [OUT.json]

CORPUS_XML holds act-public/ and secondary-legislation-pco-drafted/;
IDS.json.gz is the corpus index (`tools/corpus_index.py`). Structural
checks of published text, not legal advice.
"""

from __future__ import annotations

import collections
import glob
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.cite import fold  # noqa: E402
from nzlaw.corpus import CorpusIds, normal_work_id  # noqa: E402
from nzlaw.parse_xml import note_identifiers  # noqa: E402

HOST = "host"


def unique_titles(pairs) -> dict[str, str]:
    """Folded title -> work id, for titles exactly one work carries."""

    found: dict[str, set[str]] = collections.defaultdict(set)
    for title, work in pairs:
        if title:
            found[fold(title)].add(normal_work_id(work))
    return {title: next(iter(works)) for title, works in found.items() if len(works) == 1}


def outcome(index: CorpusIds, href: str, named: str) -> tuple[str, str | None]:
    holders = index.holders(href)
    if not holders:
        return "nowhere", None
    works = {normal_work_id(h["work_id"]) for h in holders if h["class"] == HOST}
    if len(works) != 1:
        return "no single host copy", None
    work = next(iter(works))
    return ("match" if work == named else "mismatch"), work


def main() -> None:
    corpus, manifest_path, index_path = (Path(arg) for arg in sys.argv[1:4])
    out = Path(sys.argv[4]) if len(sys.argv) > 4 else None
    index = CorpusIds.load(index_path)
    manifest = [json.loads(line) for line in manifest_path.read_text(encoding="utf-8").splitlines() if line]
    rules = {
        "corpus titles": unique_titles((entry["title"], entry["work_id"]) for entry in index.files),
        "manifest titles": unique_titles((entry["title"], entry["work_id"]) for entry in manifest),
    }
    counts = {name: collections.Counter() for name in rules}
    rows = {name: [] for name in rules}
    notes = collections.Counter()
    for path in sorted(glob.glob(str(corpus / "*" / "*.xml"))):
        root = ET.parse(path).getroot()
        for note in root.iter("history-note"):
            hrefs = [node.get("href") for node in note.iter("amending-provision") if node.get("href")]
            if not hrefs:
                continue
            text = " ".join("".join(note.itertext()).split())
            if note_identifiers(text):
                continue
            elements = [" ".join("".join(node.itertext()).split()) for node in note.iter("amending-leg")]
            legs = [leg for leg in dict.fromkeys(elements) if leg]
            notes["no identifier"] += 1
            notes[f"no identifier, distinct amending-legs {min(len(legs), 2)}{'+' if len(legs) >= 2 else ''}"] += 1
            if len(legs) != 1:
                continue
            for name, titles in rules.items():
                named = titles.get(fold(legs[0]))
                if not named:
                    continue
                for href in hrefs:
                    result, holder = outcome(index, href, named)
                    counts[name]["links"] += 1
                    counts[name][result] += 1
                    rows[name].append({
                        "file": Path(path).name, "note": note.get("id"), "amending_leg": legs[0],
                        "amending_leg_elements": len(elements), "named_work_id": named, "href": href,
                        "outcome": result, "holder_work_id": holder,
                    })
    print("history notes with an amending-provision href and no identifier:", notes["no identifier"])
    for key in sorted(k for k in notes if k != "no identifier"):
        print(f"   {key}: {notes[key]}")
    for name in rules:
        c = counts[name]
        print(f"{name}: {c['links']} links named by the one amending-leg title; "
              f"match {c['match']}, nowhere {c['nowhere']}, mismatch {c['mismatch']}, "
              f"no single host copy {c['no single host copy']}")
    exact = collections.Counter(entry["title"] for entry in manifest if entry.get("title"))
    variants = {
        "manifest titles, one amending-leg element": [r for r in rows["manifest titles"]
                                                      if r["amending_leg_elements"] == 1],
        "manifest titles, exact text (no folding)": [r for r in rows["manifest titles"]
                                                     if exact[r["amending_leg"]] == 1],
    }
    variants["both"] = [r for r in variants["manifest titles, one amending-leg element"]
                        if r in variants["manifest titles, exact text (no folding)"]]
    variant_counts = {}
    for name, chosen in variants.items():
        c = collections.Counter(r["outcome"] for r in chosen)
        variant_counts[name] = {"links": len(chosen), **c}
        print(f"{name}: {len(chosen)} links; match {c['match']}, nowhere {c['nowhere']}, "
              f"mismatch {c['mismatch']}")
    for row in rows["manifest titles"]:
        if row["amending_leg_elements"] != 1 or exact[row["amending_leg"]] != 1:
            print(f"   left out by a variant: {row}")
    only_manifest = sorted({(r["file"], r["note"], r["href"]) for r in rows["manifest titles"]}
                           - {(r["file"], r["note"], r["href"]) for r in rows["corpus titles"]})
    only_corpus = sorted({(r["file"], r["note"], r["href"]) for r in rows["corpus titles"]}
                         - {(r["file"], r["note"], r["href"]) for r in rows["manifest titles"]})
    print("links named under manifest titles only:", len(only_manifest))
    for key in only_manifest:
        row = next(r for r in rows["manifest titles"] if (r["file"], r["note"], r["href"]) == key)
        print("   ", row)
    print("links named under corpus titles only:", len(only_corpus))
    for key in only_corpus:
        row = next(r for r in rows["corpus titles"] if (r["file"], r["note"], r["href"]) == key)
        print("   ", row)
    for name in rules:
        for row in rows[name]:
            if row["outcome"] != "match":
                print(f"   [{name}] {row['outcome']}: {row}")
    if out:
        out.write_text(json.dumps({"notes": dict(notes), "counts": {k: dict(v) for k, v in counts.items()},
                                   "variants": variant_counts, "rows": rows,
                                   "note": "Structural checks of published text, not legal advice."},
                                  indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                       encoding="utf-8")


if __name__ == "__main__":
    main()
