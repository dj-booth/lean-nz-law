#!/usr/bin/env python3
"""Write the canonical extract (docs/EXTRACT-FORMAT.md) from normalized JSON.

Reads every instrument JSON that tools/ingest.py wrote to NORMALIZED_DIR and
the refusal list beside it (``<dir>.refusals.json``, or --refusals), and
writes the extract of the whole corpus: a header, then for each file its
file, id, lang, note, provision and ref records, sorted by file name. The
output is gzip shards of at most 1,000,000 uncompressed bytes and a
manifest.json with each shard's row count and sha256 (of the uncompressed
lines, and of the file). Work ids come from the corpus manifest
(--manifest). Write the output outside the repository: it is derived data.

The same JSON and the same code give byte-identical output. A refused file
gets only its file record. The JSON must come from this tree's ingest: JSON
written before the extract fields existed (queue 07 item 2) is refused.

The extract is format version 3 (queue 12): version 2 and the target facts
a recount needs. ``--format-version 2`` (or 1) writes the same records
without the fields later versions added, for tools written to that version
(Astra's extract reader takes version 2 only).

Examples:
  python3 tools/ingest.py <corpus>/xml --recursive --classification pco -o <scratch>/norm --quiet
  python3 tools/extract.py <scratch>/norm --manifest <corpus>/manifest.jsonl -o <scratch>/extract
  python3 tools/extract_check.py <scratch>/extract/manifest.json --expect results/extract/manifest.json
  python3 tools/extract.py <scratch>/norm --manifest <corpus>/manifest.jsonl -o <scratch>/extract-v2 \\
      --format-version 2
  python3 tools/extract_check.py <scratch>/extract-v2/manifest.json --expect results/extract/manifest-v2.json

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zlib
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nzlaw.extract_format import (AMEND_GROUP_KINDS, FORMAT, INSTRUMENT_STATUSES, SHARD_LIMIT, VERSION,  # noqa: E402
                                  VERSIONS, canonical_line, project, write_shards)
from nzlaw.parse_xml import NON_OPERATIVE_BLOCKS, non_operative  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# The code that decides what the extract holds; its hash is the header's
# parser_revision.
CODE = (
    "tools/extract.py",
    "tools/ingest.py",
    "tools/nzlaw/__init__.py",
    "tools/nzlaw/cite.py",
    "tools/nzlaw/extract_format.py",
    "tools/nzlaw/ingest.py",
    "tools/nzlaw/parse_xml.py",
)
# Keys the normalized JSON must have for the extract.
NEEDED = ("notes", "maori_tags", "lang_attr")


class ExtractError(Exception):
    """The inputs cannot give a sound extract (old JSON, a repeated file name,
    counts that do not add up)."""


def parser_revision() -> str:
    digest = hashlib.sha256()
    for name in CODE:
        digest.update(name.encode() + b"\0" + (ROOT / name).read_bytes() + b"\0")
    return "sha256:" + digest.hexdigest()


def file_name(source_path: str) -> str:
    return PurePosixPath(source_path.replace("\\", "/")).name


def work_ids(manifest: Path | None) -> dict[str, str]:
    """XML file name -> work id, from the corpus manifest (manifest.jsonl)."""

    found: dict[str, str] = {}
    if manifest is None:
        return found
    with manifest.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            if row.get("xml_path") and row.get("work_id"):
                found[file_name(row["xml_path"])] = row["work_id"]
    return found


def id_scope(item: dict, target: bool) -> str:
    """An id's scope (format version 3): ``host``, ``non-operative`` or
    ``non-host``, from its target or non-target record.

    The parser's ``block`` names the block that decides (``operative`` in
    host text), and its ``host`` says whether a host reference may land on
    the element (``parse_xml.resolvable``). An amendment-schedule group is
    read with the amendment schedules and non-operative matter opening no
    block: it is ``host`` exactly when the parser's ``host`` is true, and
    ``non-host`` otherwise. For every other element the block decides, and
    the parser's ``host`` must agree with it."""

    if target and item["kind"] in AMEND_GROUP_KINDS:
        return "host" if item["host"] else "non-host"
    block = item["block"]
    if block == "operative":
        scope = "host"
    elif block in NON_OPERATIVE_BLOCKS:
        scope = "non-operative"
    else:
        scope = "non-host"
    if (scope != "non-host") != bool(item["host"]):
        raise ExtractError(f"id {item['id']} (kind {item['kind']}): block {block!r} and host {item['host']!r} "
                           "disagree; the normalized JSON is not this parser's")
    return scope


def numbered(kind: str, name: str, items: list[dict]) -> list[dict]:
    """Records of one type in document order, with their ordinals."""

    rows = []
    for ordinal, item in enumerate(sorted(items, key=lambda entry: entry["order"]), 1):
        rows.append({"type": kind, "file": name, "ordinal": ordinal, **item})
    return rows


def document_rows(document: dict, work: str | None) -> list[dict]:
    """The records of one read file, in stream order."""

    missing = [key for key in NEEDED if key not in document]
    if missing:
        raise ExtractError(f"{document.get('source_path')}: normalized JSON lacks {missing}; "
                           "it was written before the extract fields existed; run tools/ingest.py again")
    name = file_name(document["source_path"])
    if document.get("status") not in INSTRUMENT_STATUSES:
        raise ExtractError(f"{document.get('source_path')}: instrument status {document.get('status')!r} "
                           f"is not one of {list(INSTRUMENT_STATUSES)}")
    rows = [{
        "type": "file", "file": name, "ordinal": 1, "work": work, "root": document["kind"],
        "root_id": document["id"] or None, "root_lang": document["lang_attr"], "lang": document["lang"],
        "accepted": True, "reasons": [], "status": document["status"],
    }]
    try:
        ids = [{"id": item["id"], "kind": item["kind"], "class": "target", "status": item["status"],
                "scope": id_scope(item, True), "order": item["order"]}
               for item in document["targets"]]
        ids += [{"id": item["id"], "kind": item["kind"], "class": "non-target", "status": item["status"],
                 "scope": id_scope(item, False), "order": item["order"]}
                for item in document["non_targets"]]
    except KeyError as error:
        raise ExtractError(f"{document.get('source_path')}: an id record lacks {error}; the normalized JSON was "
                           "written before the version 3 fields existed; run tools/ingest.py again") from error
    lang = [{"id": item["id"], "kind": item["kind"], "lang": "mi-NZ", "order": item["order"]}
            for item in document["maori_tags"]]
    notes = [{key: item[key] for key in ("id", "provision_id", "identifiers", "titles", "dates", "order")}
             for item in document["notes"]]
    provisions = [{
        "id": item["id"] or None, "kind": item["kind"],
        "label": None if item.get("label_missing") else item["label"],
        "path": item["path"], "host": item["host"], "non_operative": non_operative(item), "status": item["status"],
        "deletion-status": item["deletion_status"], "lang": item["lang"], "order": item["order"],
    } for item in document["provisions"] + document["non_host_provisions"]]
    refs = [{
        "kind": item["kind"], "ref_id": item["ref_id"] or None, "href": item["href"] or None,
        "host": item["host"], "non_operative": non_operative(item), "site_id": item["site_target"],
        "site_status": item["site_status"], "order": item["order"],
        # Version 3: the leg-title hrefs of the citation around an extref
        # (parse_xml.citation_titles); the parser reads them for extrefs only.
        "citation_titles": list(item.get("citation_titles") or []) if item["kind"] == "extref" else [],
    } for item in document["refs"]]
    for kind, items in (("id", ids), ("lang", lang), ("note", notes), ("provision", provisions), ("ref", refs)):
        for row in numbered(kind, name, items):
            del row["order"]
            rows.append(row)
    return rows


def refusal_rows(refusal: dict, work: str | None) -> list[dict]:
    """The one record of a refused file."""

    reasons = [item["reason"] for item in refusal.get("reasons") or [refusal]]
    root_lang = refusal.get("root_lang")
    return [{
        "type": "file", "file": file_name(refusal["file"]), "ordinal": 1, "work": work,
        "root": refusal.get("root"), "root_id": refusal.get("root_id"), "root_lang": root_lang,
        "lang": None if refusal.get("root") is None else (root_lang or "en-NZ"),
        "accepted": False, "reasons": list(dict.fromkeys(reasons)),
        # Version 3: the parser did not read the file, so not its status either.
        "status": None,
    }]


def build(normalized: Path, refusals_path: Path | None, manifest: Path | None, out: Path,
          limit: int = SHARD_LIMIT, version: int = VERSION) -> dict:
    """Write the extract in format ``version`` (the current one unless an
    earlier one is asked for: the same records without the later fields)
    and return its manifest."""

    if version not in VERSIONS:
        raise ExtractError(f"format version {version} is not one of {list(VERSIONS)}")
    works = work_ids(manifest)
    packed: dict[str, bytes] = {}

    def line(row: dict) -> bytes:
        return canonical_line(row if version == VERSION else project(row, version))

    def keep(rows: list[dict]) -> None:
        name = rows[0]["file"]
        if name in packed:
            raise ExtractError(f"two inputs give the file name {name}")
        packed[name] = zlib.compress(b"".join(line(row) for row in rows), 1)

    for path in sorted(Path(normalized).glob("*.json")):
        document = json.loads(path.read_text(encoding="utf-8"))
        keep(document_rows(document, works.get(file_name(document["source_path"]))))
    read = len(packed)
    refused = []
    files_read = None
    if refusals_path is not None and refusals_path.exists():
        listing = json.loads(refusals_path.read_text(encoding="utf-8"))
        refused = listing.get("refusals", [])
        files_read = (listing.get("summary") or {}).get("files_read")
    for refusal in refused:
        keep(refusal_rows(refusal, works.get(file_name(refusal["file"]))))
    if files_read is not None and files_read != read + len(refused):
        raise ExtractError(f"the refusal list says {files_read} files were read, but there are {read} JSON "
                           f"files and {len(refused)} refusals; is the JSON directory from the same run?")
    header = {"type": "header", "format": FORMAT, "version": version, "parser": "claude",
              "parser_revision": parser_revision(), "corpus_files": len(packed)}

    def lines():
        yield canonical_line(header)
        for name in sorted(packed):
            data = zlib.decompress(packed[name])
            start = 0
            while start < len(data):
                end = data.index(b"\n", start) + 1
                yield data[start:end]
                start = end

    return write_shards(lines(), out, header, limit)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("normalized", type=Path, help="directory of instrument JSON from tools/ingest.py")
    parser.add_argument("-o", "--out", type=Path, required=True, help="directory for the shards and manifest")
    parser.add_argument("--refusals", type=Path,
                        help="the ingest refusal list (default: <normalized>.refusals.json beside it)")
    parser.add_argument("--manifest", type=Path, help="the corpus manifest.jsonl, for work ids")
    parser.add_argument("--format-version", type=int, choices=VERSIONS, default=VERSION,
                        help="write this version of the format (default %(default)s); an earlier one is the same "
                             "records without the fields later versions added")
    parser.add_argument("--shard-bytes", type=int, default=SHARD_LIMIT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    refusals = args.refusals or args.normalized.with_name(args.normalized.name + ".refusals.json")
    try:
        manifest = build(args.normalized, refusals, args.manifest, args.out, args.shard_bytes, args.format_version)
    except ExtractError as error:
        print(error, file=sys.stderr)
        return 2
    print(json.dumps({key: manifest[key] for key in ("corpus_files", "rows", "rows_by_type", "parser_revision")}
                     | {"shards": len(manifest["shards"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
