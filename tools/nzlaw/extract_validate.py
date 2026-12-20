"""Checking a canonical extract (docs/EXTRACT-FORMAT.md): the stream
validator, a manifest against its shards, and a manifest against an expected
one.

This is kept apart from ``extract_format`` on purpose: that module decides
the bytes of an extract, and its hash is part of the extract's
``parser_revision`` (``CODE`` in ``tools/extract.py``). A change to the
checks here does not change any extract.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .extract_format import (
    MANIFEST_FORMAT,
    SHARD_LIMIT,
    TARGET_KINDS,
    TYPE_RANK,
    VERSION,
    VERSIONS,
    canonical_line,
    field_problems,
    read_bytes,
    sort_key,
    version_of,
)


class Validator:
    """Checks a stream of lines against the spec, one file at a time.

    ``feed`` takes lines in stream order; ``finish`` returns the problems
    found (each a string) and the row counts by type. Problems are capped at
    ``limit`` (the count of all problems is still kept). The records are
    checked against the format version their header declares (version 1
    has no ``non_operative`` field; version 3 adds the target facts, and
    their agreement with the rows that name the same element is checked).
    """

    def __init__(self, limit: int = 200, allow_missing: frozenset = frozenset()):
        self.limit = limit
        self.allow_missing = frozenset(allow_missing)
        self.problems: list[str] = []
        self.problem_count = 0
        self.counts: dict[str, int] = {}
        self.header: dict | None = None
        self.version = VERSION
        self.lines = 0
        self.last_key: tuple | None = None
        self.files = 0
        self._file: str | None = None
        self._rows: dict[str, list[dict]] = {}

    def problem(self, text: str) -> None:
        self.problem_count += 1
        if len(self.problems) < self.limit:
            self.problems.append(text)

    def feed(self, line: bytes) -> None:
        self.lines += 1
        where = f"line {self.lines}"
        if not line.endswith(b"\n"):
            self.problem(f"{where}: no newline at the end")
        try:
            row = json.loads(line)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            self.problem(f"{where}: not JSON ({error})")
            return
        if not isinstance(row, dict):
            self.problem(f"{where}: not a JSON object")
            return
        if canonical_line(row) != (line if line.endswith(b"\n") else line + b"\n"):
            self.problem(f"{where}: not in canonical form (sorted keys, no spaces, UTF-8)")
        kind = row.get("type")
        self.counts[kind] = self.counts.get(kind, 0) + 1
        if kind == "header" and self.header is None:
            self.version = version_of(row)
        bad = field_problems(row, self.allow_missing, self.version)
        for text in bad:
            self.problem(f"{where}: {text}")
        if kind == "header":
            if self.lines != 1 or self.header is not None:
                self.problem(f"{where}: the header must be the first line, and only once")
            self.header = row
            return
        if self.lines == 1:
            self.problem(f"{where}: the first line is not a header")
        if kind not in TYPE_RANK or not isinstance(row.get("file"), str) or not isinstance(row.get("ordinal"), int):
            return
        key = sort_key(row)
        if self.last_key is not None and key <= self.last_key:
            self.problem(f"{where}: out of order or repeated: {key[1:]} after {self.last_key[1:]}")
        self.last_key = key
        if row["file"] != self._file:
            self._close_file()
            self._file = row["file"]
            self.files += 1
        if not bad:
            # A row with field problems is reported once, above, and kept
            # out of the checks across the file's records.
            self._rows.setdefault(kind, []).append(row)

    def _close_file(self) -> None:
        if self._file is None:
            return
        name, rows = self._file, self._rows
        self._file, self._rows = None, {}
        files = rows.get("file", [])
        if len(files) != 1:
            self.problem(f"{name}: {len(files)} file records, expected 1")
            return
        record = files[0]
        for kind, items in rows.items():
            ordinals = [item["ordinal"] for item in items]
            if ordinals != list(range(1, len(items) + 1)):
                self.problem(f"{name}: {kind} ordinals are not 1..{len(items)}")
        if not record.get("accepted"):
            others = sorted(kind for kind in rows if kind != "file")
            if others:
                self.problem(f"{name}: refused, but has {others} records")
            if not record.get("reasons"):
                self.problem(f"{name}: refused with no reasons")
            if self.version >= 3 and record.get("status") is not None:
                self.problem(f"{name}: refused, but has the instrument status {record['status']!r}")
            return
        if self.version >= 3 and record.get("status") is None:
            self.problem(f"{name}: read, but has no instrument status")
        if record.get("reasons"):
            self.problem(f"{name}: read, but lists reasons {record['reasons']}")
        if "lang" in record and record.get("lang") != (record.get("root_lang") or "en-NZ"):
            self.problem(f"{name}: lang {record.get('lang')!r} is not root_lang {record.get('root_lang')!r} "
                         "or the en-NZ default")
        ids: dict[str, list[dict]] = {}
        for item in rows.get("id", []):
            ids.setdefault(item["id"], []).append(item)
            # The root is the first element in document order, so a root
            # with an id is the first id row.
            is_root = item["ordinal"] == 1 and item["id"] == record.get("root_id") and item["kind"] == record.get("root")
            if (item["class"] == "target") != (item["kind"] in TARGET_KINDS or is_root):
                self.problem(f"{name}: id {item['id']} kind {item['kind']} has class {item['class']}")
        if record.get("root_id") and record["root_id"] not in ids:
            self.problem(f"{name}: root id {record['root_id']} has no id row")

        def has(ident, kinds=None, target=False) -> bool:
            for item in ids.get(ident, []):
                if (kinds is None or item["kind"] in kinds) and (not target or item["class"] == "target"):
                    return True
            return False

        for item in rows.get("provision", []):
            if item["id"] is not None and not has(item["id"], {item["kind"]}, target=True):
                self.problem(f"{name}: provision {item['ordinal']} id {item['id']} has no target id row of kind {item['kind']}")
            if item["label"] and (not item["path"] or item["path"][-1] != item["label"]):
                self.problem(f"{name}: provision {item['ordinal']} path {item['path']} does not end in its label")
            if item["kind"] != "prov" and not item["label"]:
                self.problem(f"{name}: provision {item['ordinal']} is a {item['kind']} with no label")
            if item["host"] and item.get("non_operative"):
                self.problem(f"{name}: provision {item['ordinal']} is both host and non-operative")
        for item in rows.get("ref", []):
            if item["ref_id"] is not None and not has(item["ref_id"], {item["kind"]}):
                self.problem(f"{name}: ref {item['ordinal']} ref_id {item['ref_id']} has no id row of kind {item['kind']}")
            if item["site_id"] is not None and not has(item["site_id"], target=True):
                self.problem(f"{name}: ref {item['ordinal']} site_id {item['site_id']} is not a target id")
            if item["host"] and item.get("non_operative"):
                self.problem(f"{name}: ref {item['ordinal']} is both host and non-operative")
        for item in rows.get("note", []):
            if item["id"] is not None and not has(item["id"], {"history-note"}):
                self.problem(f"{name}: note {item['ordinal']} id {item['id']} has no history-note id row")
            if item["provision_id"] is not None and not has(item["provision_id"], {"prov"}):
                self.problem(f"{name}: note {item['ordinal']} provision_id {item['provision_id']} is not a prov id")
        for item in rows.get("lang", []):
            if item["id"] is not None and not has(item["id"]):
                self.problem(f"{name}: lang {item['ordinal']} id {item['id']} has no id row")
        if self.version >= 3:
            self._check_target_facts(name, record, rows, ids)

    def _check_target_facts(self, name: str, record: dict, rows: dict[str, list[dict]],
                            ids: dict[str, list[dict]]) -> None:
        """Version 3: an id row's status and scope agree with the other rows
        that describe the same element. The root is host text and live (the
        parser reads an instrument's status from its root's attributes, into
        the file record). A provision's id row has the provision's status and
        the scope its host and non_operative fields give; so does the id row
        of a reference element that has an id, with the reference's site
        status. Only an extref has citation titles."""

        def scope(item: dict) -> str:
            return "host" if item["host"] else "non-operative" if item.get("non_operative") else "non-host"

        def agrees(ident: str, kind: str, status: str, where: str, target: bool) -> bool:
            return any(row["kind"] == kind and row["status"] == status and row["scope"] == where
                       and (row["class"] == "target") == target for row in ids.get(ident, []))

        first = rows.get("id", [None])[0]
        if first is not None and first["ordinal"] == 1 and first["id"] == record.get("root_id") \
                and first["kind"] == record.get("root") and (first["scope"], first["status"]) != ("host", "live"):
            self.problem(f"{name}: the root id {first['id']} has scope {first['scope']!r} and status "
                         f"{first['status']!r}, not host and live")
        for item in rows.get("provision", []):
            if item["id"] is not None and not agrees(item["id"], item["kind"], item["status"], scope(item), True):
                self.problem(f"{name}: provision {item['ordinal']} id {item['id']} has no target id row with its "
                             f"status {item['status']!r} and scope {scope(item)!r}")
        for item in rows.get("ref", []):
            if item["ref_id"] is not None and not agrees(item["ref_id"], item["kind"], item["site_status"],
                                                         scope(item), False):
                self.problem(f"{name}: ref {item['ordinal']} ref_id {item['ref_id']} has no id row with its site "
                             f"status {item['site_status']!r} and scope {scope(item)!r}")
            if item["citation_titles"] and item["kind"] != "extref":
                self.problem(f"{name}: ref {item['ordinal']} is a {item['kind']} with citation titles")

    def finish(self) -> tuple[list[str], dict[str, int]]:
        self._close_file()
        if self.header is None:
            self.problem("no header")
        elif self.header.get("corpus_files") != self.files:
            self.problem(f"header corpus_files {self.header.get('corpus_files')} but {self.files} files")
        return self.problems, dict(sorted((str(key), value) for key, value in self.counts.items()))


def check_manifest(manifest_path: Path) -> list[str]:
    """Shard files against their manifest: rows, uncompressed size and hash,
    the size limit, first and last file, totals and the header."""

    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems = []
    version = manifest.get("version")
    if manifest.get("format") != MANIFEST_FORMAT or type(version) is not int or version not in VERSIONS:
        problems.append("manifest: wrong format or version")
    rows = 0
    by_type: dict[str, int] = {}
    header = None
    for shard in manifest.get("shards", []):
        # A manifest written to another schema (the draft's has no sizes or
        # file names) is reported, and what it does hold is still checked.
        lacking = [key for key in SHARD_KEYS if key not in shard]
        if lacking:
            problems.append(f"{shard.get('path')}: the manifest lacks {lacking}")
        if "path" not in shard:
            continue
        path = manifest_path.parent / shard["path"]
        if not path.exists():
            problems.append(f"{shard['path']}: missing")
            continue
        data = read_bytes(path)
        lines = data.splitlines(keepends=True)
        if "rows" in shard and len(lines) != shard["rows"]:
            problems.append(f"{shard['path']}: {len(lines)} rows, manifest says {shard['rows']}")
        if ("jsonl_sha256" in shard and hashlib.sha256(data).hexdigest() != shard["jsonl_sha256"]) or (
                "jsonl_bytes" in shard and len(data) != shard["jsonl_bytes"]):
            problems.append(f"{shard['path']}: uncompressed bytes do not match the manifest")
        if len(data) > manifest.get("shard_limit_bytes", SHARD_LIMIT) and len(lines) > 1:
            problems.append(f"{shard['path']}: {len(data)} bytes, over the limit")
        files = []
        for line in lines:
            row = json.loads(line)
            by_type[row.get("type")] = by_type.get(row.get("type"), 0) + 1
            if row.get("type") == "header":
                header = row
            elif "file" in row:
                files.append(row["file"])
        if files and "first_file" in shard and (files[0] != shard.get("first_file")
                                                or files[-1] != shard.get("last_file")):
            problems.append(f"{shard['path']}: first or last file does not match the manifest")
        rows += len(lines)
    if rows != manifest.get("rows"):
        problems.append(f"manifest: rows {manifest.get('rows')} but shards hold {rows}")
    if dict(sorted(by_type.items())) != manifest.get("rows_by_type"):
        problems.append("manifest: rows_by_type does not match the shards")
    if header is not None:
        for key in ("version", "parser", "parser_revision", "corpus_files"):
            if header.get(key) != manifest.get(key):
                problems.append(f"manifest: {key} differs from the header")
    return problems


# What two manifests of the same extract share on any machine. The
# compressed bytes and their hash depend on the zlib build, so they are not
# compared.
MANIFEST_KEYS = ("format", "version", "parser", "parser_revision", "corpus_files", "rows", "rows_by_type",
                 "shard_limit_bytes")
SHARD_KEYS = ("path", "rows", "jsonl_bytes", "jsonl_sha256", "first_file", "last_file")


def compare_manifests(actual: dict, expected: dict) -> list[str]:
    """Differences between an extract's manifest and an expected one (a
    committed manifest that a regenerated extract must match)."""

    problems = [f"manifest: {key} is {actual.get(key)!r}, expected {expected.get(key)!r}"
                for key in MANIFEST_KEYS if actual.get(key) != expected.get(key)]
    shards, wanted = actual.get("shards", []), expected.get("shards", [])
    if len(shards) != len(wanted):
        problems.append(f"manifest: {len(shards)} shards, expected {len(wanted)}")
    for shard, want in zip(shards, wanted):
        for key in SHARD_KEYS:
            if shard.get(key) != want.get(key):
                problems.append(f"{want.get('path')}: {key} differs from the expected manifest")
                break
    return problems
