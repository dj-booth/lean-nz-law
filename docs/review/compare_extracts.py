#!/usr/bin/env python3
"""Compare two canonical extracts row by row (queue 07 item 3).

  python3 docs/review/compare_extracts.py A B -o OUT

A and B are extracts in the format of docs/EXTRACT-FORMAT.md: a
manifest.json, a directory of shards, or one .jsonl[.gz] file. Every row
of A is joined to its counterpart in B, and every difference is put in one
class from a fixed list (the spec's "Comparing two extracts"):

- file: joined on the file name. ``file missing`` / ``file extra`` (a file
  only one extract has; all its rows count there), ``accepted-by-one-only``
  (all rows of a file that one side read and the other refused), and
  ``file <field> differs``.
- id: joined on the id and its occurrence in the file. ``id missing``,
  ``id extra``, ``id kind differs``, ``id class differs``.
- provision, ref, note, lang: the two files' rows of the type are aligned
  in document order on an identity (provision kind, id, label; ref kind,
  ref_id, href; note id; lang kind, id) with difflib. Equal runs pair in
  order; a replaced run pairs in order up to the shorter length and the
  rest is missing or extra. Each pair is compared field by field:
  ``<type> missing``, ``<type> extra``, ``<type> <field> differs``.

A pair that differs in two fields counts once in each class. Anything that
fits no class is ``unclassified``: a line that is not a JSON object, an
unknown record type, a field the type does not have, a field that only some
rows of one side carry, a repeated (file, type, ordinal), rows out of
stream order, rows of a file with no file record. It must be zero. A field
that one side's rows of a type never carry is listed once under ``schema``
and left out of that type's comparison. A field that neither side carries
(a field of a later format version than both) is left out without a
listing.

Output: OUT/summary.json (the counts, both over all files and over the
files both sides read) and OUT/rows/diff-NNNNN.jsonl.gz, one row per
difference in stream order, in gzip shards of at most 1,000,000
uncompressed bytes, with OUT/rows/manifest.json. The rows are derived data:
write OUT outside the repository.

Exit status: 0 when the run completed and every difference has a class;
1 when some rows are unclassified; 2 when an input cannot be read.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
from difflib import SequenceMatcher
from pathlib import Path
from typing import Iterator

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw.extract_format import FIELDS, NOTICE, RECORD_TYPES, SHARD_LIMIT, TYPE_RANK, iter_lines  # noqa: E402

FORMAT = "nzlaw-extract-compare"
VERSION = 1
SIDES = ("a", "b")
BOOK = ("type", "file", "ordinal")
# status: format version 3, like id status and scope and ref
# citation_titles; an earlier side never carries them (``schema``).
FILE_FIELDS = ("work", "root", "root_id", "root_lang", "lang", "reasons", "status")
IDENTITY = {
    "provision": ("kind", "id", "label"),
    "ref": ("kind", "ref_id", "href"),
    "note": ("id",),
    "lang": ("kind", "id"),
}
# What a difference row names its pair by (A's values).
KEY_FIELDS = {**IDENTITY, "id": ("id",), "file": ()}
COMPARED = {
    "file": FILE_FIELDS,
    "id": ("kind", "class", "status", "scope"),
    # non_operative: format version 2; a version 1 side never carries it
    # (``schema``).
    "provision": ("id", "kind", "label", "path", "host", "non_operative", "status", "deletion-status", "lang"),
    "ref": ("kind", "ref_id", "href", "host", "non_operative", "site_id", "site_status", "citation_titles"),
    "note": ("id", "provision_id", "identifiers", "titles", "dates"),
    "lang": ("id", "kind", "lang"),
}
CLASSES = (
    ["file missing", "file extra", "accepted-by-one-only"]
    + [f"file {field} differs" for field in FILE_FIELDS]
    + [name for kind in ("id", "provision", "ref", "note", "lang")
       for name in [f"{kind} missing", f"{kind} extra"] + [f"{kind} {field} differs" for field in COMPARED[kind]]]
    + ["unclassified"]
)
MISSING = object()


class InputError(Exception):
    """An extract cannot be read at all."""


class Side:
    """One extract, read file by file, with the problems that make rows
    unclassified."""

    def __init__(self, name: str, source: Path):
        self.name = name
        self.source = source
        self.header: dict | None = None
        self.rows_by_type: dict[str, int] = {}
        # (type, field) -> rows of that type that do not carry the field.
        self.lacking: dict[tuple[str, str], int] = {}
        self.unclassified: list[dict] = []

    def problem(self, text: str, line: bytes | None = None) -> None:
        self.unclassified.append({"side": self.name, "problem": text,
                                  "line": None if line is None else line[:300].decode("utf-8", "replace")})

    def files(self) -> Iterator[tuple[str, dict[str, list[dict]]]]:
        """(file name, rows by type) in stream order."""

        try:
            lines = iter_lines(self.source)
            current: str | None = None
            rows: dict[str, list[dict]] = {}
            seen_files: set[str] = set()
            last_key: tuple | None = None
            for line in lines:
                try:
                    row = json.loads(line)
                except ValueError:
                    self.problem("not JSON", line)
                    continue
                if not isinstance(row, dict):
                    self.problem("not a JSON object", line)
                    continue
                kind = row.get("type")
                if kind == "header":
                    if self.header is not None:
                        self.problem("a second header", line)
                    self.header = row
                    continue
                if kind not in FIELDS or not isinstance(row.get("file"), str) or not isinstance(row.get("ordinal"), int):
                    self.problem("unknown record type, or no file or ordinal", line)
                    continue
                unknown = sorted(set(row) - set(FIELDS[kind]))
                if unknown:
                    self.problem(f"{kind}: fields the type does not have {unknown}", line)
                    continue
                for field in FIELDS[kind]:
                    if field not in row:
                        self.lacking[(kind, field)] = self.lacking.get((kind, field), 0) + 1
                self.rows_by_type[kind] = self.rows_by_type.get(kind, 0) + 1
                key = (row["file"], TYPE_RANK[kind], row["ordinal"])
                if last_key is not None and key <= last_key:
                    self.problem("repeated (file, type, ordinal), or out of stream order", line)
                    continue
                last_key = key
                if row["file"] != current:
                    if current is not None:
                        yield current, rows
                    if row["file"] in seen_files:
                        self.problem("a file's rows are not together", line)
                    current, rows = row["file"], {}
                    seen_files.add(current)
                rows.setdefault(kind, []).append(row)
            if current is not None:
                yield current, rows
        except (OSError, EOFError, gzip.BadGzipFile, KeyError, ValueError) as error:
            raise InputError(f"{self.source}: {error}") from error


class Shards:
    """Diff rows to gzip shards of at most ``limit`` uncompressed bytes."""

    def __init__(self, out_dir: Path, limit: int):
        self.out_dir = out_dir
        self.limit = limit
        out_dir.mkdir(parents=True, exist_ok=True)
        for old in out_dir.glob("diff-*.jsonl.gz"):
            old.unlink()
        self.shards: list[dict] = []
        self.buffer: list[bytes] = []
        self.size = 0
        self.rows = 0

    def add(self, row: dict) -> None:
        line = (json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        if self.buffer and self.size + len(line) > self.limit:
            self.flush()
        self.buffer.append(line)
        self.size += len(line)
        self.rows += 1

    def flush(self) -> None:
        if not self.buffer:
            return
        data = b"".join(self.buffer)
        path = self.out_dir / f"diff-{len(self.shards):05d}.jsonl.gz"
        path.write_bytes(gzip.compress(data, compresslevel=9, mtime=0))
        self.shards.append({"path": path.name, "rows": len(self.buffer), "jsonl_bytes": len(data),
                            "jsonl_sha256": hashlib.sha256(data).hexdigest()})
        self.buffer, self.size = [], 0

    def close(self) -> dict:
        self.flush()
        manifest = {"format": FORMAT + "-rows", "version": VERSION, "rows": self.rows,
                    "shard_limit_bytes": self.limit, "encoding": "gzip, UTF-8 JSON Lines",
                    "shards": self.shards, "notice": NOTICE}
        (self.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n",
                                                    encoding="utf-8")
        return manifest


def hashable(value):
    return value if value is None or isinstance(value, (str, int, float)) else json.dumps(value, sort_keys=True)


def identity(row: dict, fields: tuple[str, ...]) -> tuple:
    return tuple(hashable(row.get(field)) for field in fields)


def align(a_rows: list[dict], b_rows: list[dict], fields: tuple[str, ...]) -> list[tuple[dict | None, dict | None]]:
    """The two lists aligned in document order on the identity ``fields``:
    ``(a, b)`` for a pair, ``(a, None)`` for a row only in A, ``(None, b)``
    for a row only in B, in order."""

    a_keys = [identity(row, fields) for row in a_rows]
    b_keys = [identity(row, fields) for row in b_rows]
    if a_keys == b_keys:
        return list(zip(a_rows, b_rows))
    aligned: list[tuple[dict | None, dict | None]] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a_keys, b_keys, autojunk=False).get_opcodes():
        if tag == "equal":
            aligned += zip(a_rows[i1:i2], b_rows[j1:j2])
        elif tag == "replace":
            n = min(i2 - i1, j2 - j1)
            aligned += zip(a_rows[i1:i1 + n], b_rows[j1:j1 + n])
            aligned += [(row, None) for row in a_rows[i1 + n:i2]]
            aligned += [(None, row) for row in b_rows[j1 + n:j2]]
        elif tag == "delete":
            aligned += [(row, None) for row in a_rows[i1:i2]]
        else:
            aligned += [(None, row) for row in b_rows[j1:j2]]
    return aligned


class Comparison:
    def __init__(self, a: Side, b: Side, rows: Shards):
        self.a, self.b, self.rows = a, b, rows
        self.counts = {"all_files": dict.fromkeys(CLASSES, 0), "both_accepted": dict.fromkeys(CLASSES, 0)}
        self.totals = {scope: {side: dict.fromkeys(RECORD_TYPES, 0) for side in SIDES}
                       for scope in ("all_files", "both_accepted")}
        self.files = {"in_a": 0, "in_b": 0, "in_both": 0, "accepted_by_a": 0, "accepted_by_b": 0,
                      "both_accepted": 0, "both_refused": 0, "accepted_by_one_only": [], "file_missing": [],
                      "file_extra": []}
        # Fields left out of a type's comparison (one side never carries them);
        # set once both sides have been read.
        self.skip: dict[str, set[str]] = {}

    def count(self, name: str, both: bool, row: dict) -> None:
        self.counts["all_files"][name] += 1
        if both:
            self.counts["both_accepted"][name] += 1
        self.rows.add({"class": name, **row})

    def run(self) -> None:
        a_files, b_files = self.a.files(), self.b.files()
        a_next, b_next = next(a_files, None), next(b_files, None)
        while a_next is not None or b_next is not None:
            if b_next is None or (a_next is not None and a_next[0] < b_next[0]):
                self.compare_file(a_next[0], a_next[1], None)
                a_next = next(a_files, None)
            elif a_next is None or b_next[0] < a_next[0]:
                self.compare_file(b_next[0], None, b_next[1])
                b_next = next(b_files, None)
            else:
                self.compare_file(a_next[0], a_next[1], b_next[1])
                a_next, b_next = next(a_files, None), next(b_files, None)

    def compare_file(self, name: str, a_rows: dict | None, b_rows: dict | None) -> None:
        a_file = (a_rows or {}).get("file", [None])[0]
        b_file = (b_rows or {}).get("file", [None])[0]
        for side, rows, record in (("a", a_rows, a_file), ("b", b_rows, b_file)):
            if rows is not None:
                self.files[f"in_{side}"] += 1
                if record is None:
                    getattr(self, side).problem(f"{name}: rows with no file record")
                elif record.get("accepted") is True:
                    self.files[f"accepted_by_{side}"] += 1
        both = a_file is not None and b_file is not None and a_file.get("accepted") is True \
            and b_file.get("accepted") is True
        for side, rows in (("a", a_rows), ("b", b_rows)):
            for kind, items in (rows or {}).items():
                self.totals["all_files"][side][kind] += len(items)
                if both:
                    self.totals["both_accepted"][side][kind] += len(items)
        if a_rows is None or b_rows is None:
            name_class, side, rows = ("file extra", "b", b_rows) if a_rows is None else ("file missing", "a", a_rows)
            self.files[name_class.replace(" ", "_")].append(name)
            for kind in RECORD_TYPES:
                for row in rows.get(kind, []):
                    self.count(name_class, False, {"file": name, "type": kind, side: row})
            return
        self.files["in_both"] += 1
        if a_file is None or b_file is None:
            return
        if a_file.get("accepted") != b_file.get("accepted"):
            self.files["accepted_by_one_only"].append(name)
            for side, rows in (("a", a_rows), ("b", b_rows)):
                for kind in RECORD_TYPES:
                    for row in rows.get(kind, []):
                        self.count("accepted-by-one-only", False, {"file": name, "type": kind, side: row})
            return
        if both:
            self.files["both_accepted"] += 1
        elif a_file.get("accepted") is False:
            self.files["both_refused"] += 1
        self.compare_pair("file", name, a_file, b_file, both)
        self.compare_ids(name, a_rows.get("id", []), b_rows.get("id", []), both)
        for kind in ("lang", "note", "provision", "ref"):
            for a_row, b_row in align(a_rows.get(kind, []), b_rows.get(kind, []), IDENTITY[kind]):
                if b_row is None:
                    self.count(f"{kind} missing", both, {"file": name, "type": kind, "a": a_row})
                elif a_row is None:
                    self.count(f"{kind} extra", both, {"file": name, "type": kind, "b": b_row})
                else:
                    self.compare_pair(kind, name, a_row, b_row, both)

    def compare_ids(self, name: str, a_ids: list[dict], b_ids: list[dict], both: bool) -> None:
        def keyed(rows: list[dict]) -> dict[tuple[str, int], dict]:
            seen: dict[str, int] = {}
            found = {}
            for row in rows:
                seen[row.get("id")] = seen.get(row.get("id"), 0) + 1
                found[(row.get("id"), seen[row.get("id")])] = row
            return found

        a_keyed, b_keyed = keyed(a_ids), keyed(b_ids)
        for key, row in a_keyed.items():
            if key in b_keyed:
                self.compare_pair("id", name, row, b_keyed[key], both)
            else:
                self.count("id missing", both, {"file": name, "type": "id", "a": row})
        for key, row in b_keyed.items():
            if key not in a_keyed:
                self.count("id extra", both, {"file": name, "type": "id", "b": row})

    def compare_pair(self, kind: str, name: str, a_row: dict, b_row: dict, both: bool) -> None:
        skip = self.skip.get(kind, set())
        for field in COMPARED[kind]:
            if field in skip:
                continue
            a_value, b_value = a_row.get(field, MISSING), b_row.get(field, MISSING)
            if a_value is MISSING or b_value is MISSING:
                # Counted as unclassified once the sides' schemas are known.
                continue
            if a_value != b_value or type(a_value) is not type(b_value):
                self.count(f"{kind} {field} differs", both, {
                    "file": name, "type": kind, "field": field, "a_ordinal": a_row.get("ordinal"),
                    "b_ordinal": b_row.get("ordinal"), "key": {f: a_row.get(f) for f in KEY_FIELDS[kind]},
                    "a": a_value, "b": b_value})


def schema_of(a: Side, b: Side) -> tuple[list[dict], dict[str, set[str]], list[dict]]:
    """Fields one side never carries (reported once, left out of the
    comparison), fields neither side carries (left out, not reported) and
    fields only some rows of a side carry (unclassified)."""

    def never(side: Side) -> set[tuple[str, str]]:
        return {key for key, lacking in side.lacking.items() if lacking == side.rows_by_type.get(key[0], 0)}

    neither = never(a) & never(b)
    schema, skip, partial = [], {}, []
    for side in (a, b):
        for (kind, field), lacking in sorted(side.lacking.items()):
            if kind in ("header",) or field in BOOK:
                continue
            rows = side.rows_by_type.get(kind, 0)
            if lacking == rows:
                skip.setdefault(kind, set()).add(field)
                if (kind, field) not in neither:
                    schema.append({"side": side.name, "type": kind, "field": field, "rows": rows,
                                   "note": "never carried; left out of the comparison of this type"})
            else:
                partial.append({"side": side.name, "problem": f"{kind}.{field} missing on {lacking} of {rows} rows",
                                "rows": lacking})
    return schema, skip, partial


def scan_schema(a: Side, b: Side) -> None:
    """A first pass that reads both extracts for their schemas only."""

    for side in (a, b):
        for _ in side.files():
            pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("a", type=Path, help="extract A (manifest, shard directory or .jsonl[.gz])")
    parser.add_argument("b", type=Path, help="extract B")
    parser.add_argument("-o", "--out", type=Path, required=True, help="output directory (outside the repository)")
    parser.add_argument("--shard-bytes", type=int, default=SHARD_LIMIT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        # Pass 1: the schemas, so that a field one side never carries is left
        # out of the comparison rather than counted on every row.
        first_a, first_b = Side("a", args.a), Side("b", args.b)
        scan_schema(first_a, first_b)
        schema, skip, partial = schema_of(first_a, first_b)
        # Pass 2: the comparison.
        a, b = Side("a", args.a), Side("b", args.b)
        rows = Shards(args.out / "rows", args.shard_bytes)
        comparison = Comparison(a, b, rows)
        comparison.skip = skip
        comparison.run()
    except InputError as error:
        print(error, file=sys.stderr)
        return 2
    rows_manifest = rows.close()
    unclassified = a.unclassified + b.unclassified + partial
    unclassified_count = len(a.unclassified) + len(b.unclassified) + sum(item["rows"] for item in partial)
    for scope in comparison.counts.values():
        scope["unclassified"] = unclassified_count
    summary = {
        "format": FORMAT,
        "version": VERSION,
        "completed": True,
        # The headers identify the extracts; a scratch path would not.
        "a": {"header": a.header, "rows_by_type": dict(sorted(a.rows_by_type.items()))},
        "b": {"header": b.header, "rows_by_type": dict(sorted(b.rows_by_type.items()))},
        "direction": "missing: a row of A with no counterpart in B; extra: a row of B with no counterpart in A",
        "files": comparison.files,
        "row_totals": comparison.totals,
        "classes": comparison.counts,
        "differences": {scope: sum(value for key, value in counts.items() if key != "unclassified")
                        for scope, counts in comparison.counts.items()},
        "schema": schema,
        "unclassified": {"count": unclassified_count, "first": unclassified[:50]},
        "rows": {"manifest": "rows/manifest.json", "rows": rows_manifest["rows"],
                 "shards": len(rows_manifest["shards"])},
        "notice": NOTICE,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"differences": summary["differences"], "unclassified": unclassified_count,
                      "rows": rows_manifest["rows"], "shards": len(rows_manifest["shards"])}))
    return 1 if unclassified_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
