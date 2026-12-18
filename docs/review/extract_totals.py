#!/usr/bin/env python3
"""Totals of a canonical extract, by the definitions in
docs/EXTRACT-FORMAT.md ("Expected totals"), for any parser's extract.

  python3 docs/review/extract_totals.py SOURCE [-o OUT.json]

SOURCE is a manifest.json, a directory of shards or one .jsonl[.gz] file. A
field an extract does not carry is counted under "(absent)": a version 2
extract has no instrument status, id scope or status, or citation titles
(format version 3, queue 12).

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.extract_format import NOTICE, iter_rows  # noqa: E402

ABSENT = "(absent)"


def value(row: dict, field: str):
    return row.get(field, ABSENT)


def label_of(item) -> str:
    return "null" if item is None else str(item)


def totals(source: Path) -> dict:
    header = None
    files = Counter()
    ids = Counter()
    id_kinds = Counter()
    distinct: set[str] = set()
    provisions = Counter()
    refs = Counter()
    notes = Counter()
    langs = Counter()
    lang_files: set[str] = set()
    for row in iter_rows(source):
        kind = row.get("type")
        if kind == "header":
            header = row
        elif kind == "file":
            files["files"] += 1
            files["accepted" if row.get("accepted") else "refused"] += 1
            files[f"root {label_of(value(row, 'root'))}"] += 1
            files[f"root_lang {label_of(value(row, 'root_lang'))}"] += 1
            files[f"lang {label_of(value(row, 'lang'))}"] += 1
            files["work null" if value(row, "work") is None else "work set"] += 1
            # Format version 3: the instrument's status (null if refused).
            files[f"status {label_of(value(row, 'status'))}"] += 1
        elif kind == "id":
            ids["rows"] += 1
            ids[f"class {row.get('class')}"] += 1
            id_kinds[row.get("kind")] += 1
            distinct.add(row.get("id"))
            # Format version 3: what a reference naming the id lands on.
            scope, status = value(row, "scope"), value(row, "status")
            ids[f"{row.get('class')} scope {scope}"] += 1
            ids[f"{row.get('class')} status {status}"] += 1
            if row.get("class") == "target" and scope is not ABSENT:
                ids[f"target {scope} {status}"] += 1
        elif kind == "provision":
            host = "host" if row.get("host") else "non-host"
            provisions["rows"] += 1
            provisions[host] += 1
            provisions[f"{host} {row.get('kind')}"] += 1
            # Format version 2: non-operative matter, a part of non-host.
            if value(row, "non_operative") is True:
                provisions["non-operative"] += 1
                provisions[f"non-operative {row.get('kind')}"] += 1
            elif value(row, "non_operative") is ABSENT:
                provisions["non_operative (absent)"] += 1
            label = value(row, "label")
            if label is None:
                provisions[f"label null ({host})"] += 1
            elif label == "":
                provisions[f"label empty {row.get('kind')} ({host})"] += 1
            if row.get("id") is None:
                provisions[f"id null {row.get('kind')} ({host})"] += 1
            provisions[f"{host} lang {value(row, 'lang')}"] += 1
            provisions[f"{host} status {value(row, 'status')}"] += 1
        elif kind == "ref":
            refs["rows"] += 1
            refs["host" if row.get("host") else "non-host"] += 1
            refs[f"kind {row.get('kind')}"] += 1
            if row.get("host"):
                refs[f"host kind {row.get('kind')}"] += 1
            if value(row, "non_operative") is True:
                refs["non-operative"] += 1
                refs[f"non-operative kind {row.get('kind')}"] += 1
            elif value(row, "non_operative") is ABSENT:
                refs["non_operative (absent)"] += 1
            if value(row, "ref_id") is None:
                refs[f"ref_id null {row.get('kind')}"] += 1
            if value(row, "href") is None:
                refs[f"href null {row.get('kind')}"] += 1
            if value(row, "site_id") is None:
                refs["site_id null"] += 1
            refs[f"site_status {value(row, 'site_status')}"] += 1
            # Format version 3: the leg-title hrefs of an extref's citation.
            titles = value(row, "citation_titles")
            if titles is ABSENT:
                refs["citation_titles (absent)"] += 1
            elif titles:
                refs[f"with citation titles {row.get('kind')}"] += 1
                refs["with one citation title" if len(titles) == 1 else "with several citation titles"] += 1
                refs["citation titles"] += len(titles)
                refs["citation titles empty"] += titles.count("")
        elif kind == "note":
            notes["rows"] += 1
            if value(row, "id") is not None:
                notes["with id"] += 1
            if value(row, "provision_id") is not None:
                notes["with provision_id"] += 1
            found = value(row, "identifiers")
            if isinstance(found, list):
                notes["identifiers"] += len(found)
                if not found:
                    notes["with no identifier"] += 1
            for field in ("titles", "dates"):
                if isinstance(value(row, field), list):
                    notes[field] += len(row[field])
        elif kind == "lang":
            langs["rows"] += 1
            lang_files.add(row.get("file"))
            if value(row, "id") is None:
                langs["id null"] += 1
            langs[f"kind {row.get('kind')}"] += 1
    langs["files"] = len(lang_files)
    ids["distinct ids"] = len(distinct)
    return {
        # The name only: a scratch directory's path says nothing about the extract.
        "source": Path(source).name,
        "parser": (header or {}).get("parser"),
        "version": (header or {}).get("version"),
        "parser_revision": (header or {}).get("parser_revision"),
        "files": dict(sorted(files.items())),
        "ids": dict(sorted(ids.items())),
        "id_rows_by_kind": dict(sorted(id_kinds.items(), key=lambda item: (-item[1], item[0]))),
        "provisions": dict(sorted(provisions.items())),
        "refs": dict(sorted(refs.items())),
        "notes": dict(sorted(notes.items())),
        "lang": dict(sorted(langs.items())),
        "notice": NOTICE,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("-o", "--out", type=Path)
    args = parser.parse_args(argv)
    text = json.dumps(totals(args.source), indent=1, ensure_ascii=False) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
