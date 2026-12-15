"""The canonical extract format, ``nzlaw-extract`` version 1.

``docs/EXTRACT-FORMAT.md`` is the spec. This module holds what the
emitter (``tools/extract.py``), the validator (``tools/extract_check.py``)
and the comparison (``docs/review/compare_extracts.py``) share: the fields
of each record type, the canonical serialization of a line, the sort order,
reading an extract (a manifest, a directory of shards, or one file) and
writing shards with their manifest.

Structural checks only, not legal advice.
"""

from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
from typing import Iterable, Iterator

FORMAT = "nzlaw-extract"
MANIFEST_FORMAT = "nzlaw-extract-manifest"
VERSION = 1
NOTICE = "Structural checks only, never legal advice."
SHARD_LIMIT = 1_000_000
SHARD_NAME = "extract-{:05d}.jsonl.gz"

# Record types in stream order inside one file (their names, sorted).
RECORD_TYPES = ("file", "id", "lang", "note", "provision", "ref")
TYPE_RANK = {name: rank for rank, name in enumerate(RECORD_TYPES)}

TARGET_KINDS = frozenset({
    "prov", "subprov", "label-para", "part", "subpart", "schedule",
    "head1", "head2", "head3", "head4", "head5", "head6",
    "crosshead", "form", "preamble", "def-para",
    "schedule.amendments.group1", "schedule.amendments.group2", "schedule.amendments.group3",
})
STATUSES = ("live", "repealed", "expired", "not-in-force")
PROVISION_KINDS = ("prov", "subprov", "label-para")
ID_CLASSES = ("target", "non-target")

# Field value shapes: "str", "str?" (string or null), "int", "bool",
# "[str]" (list of strings), or a tuple of allowed values.
COMMON = {"type": "str", "file": "str", "ordinal": "int"}
FIELDS: dict[str, dict] = {
    "header": {"type": "str", "format": (FORMAT,), "version": (VERSION,), "parser": "str",
               "parser_revision": "str", "corpus_files": "int"},
    "file": {**COMMON, "work": "str?", "root": "str?", "root_id": "str?", "root_lang": "str?", "lang": "str?",
             "accepted": "bool", "reasons": "[str]"},
    "id": {**COMMON, "id": "str", "kind": "str", "class": ID_CLASSES},
    "lang": {**COMMON, "id": "str?", "kind": "str", "lang": ("mi-NZ",)},
    "note": {**COMMON, "id": "str?", "provision_id": "str?", "identifiers": "[str]", "titles": "[str]",
             "dates": "[str]"},
    "provision": {**COMMON, "id": "str?", "kind": PROVISION_KINDS, "label": "str?", "path": "[str]",
                  "host": "bool", "status": STATUSES, "deletion-status": "str?", "lang": "str"},
    "ref": {**COMMON, "kind": "str", "ref_id": "str?", "href": "str?", "host": "bool", "site_id": "str?",
            "site_status": STATUSES},
}


def canonical_line(row: dict) -> bytes:
    """One record as its canonical line, newline included."""

    return (json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def sort_key(row: dict) -> tuple:
    """Stream order: the header first, then (file, record type, ordinal)."""

    if row.get("type") == "header":
        return (0, "", -1, 0)
    return (1, row["file"], TYPE_RANK.get(row["type"], len(RECORD_TYPES)), row["ordinal"])


def shape_ok(value, shape) -> bool:
    if isinstance(shape, tuple):
        # type() as well as ==, so that true never passes for 1.
        return any(type(value) is type(option) and value == option for option in shape)
    if shape == "str":
        return isinstance(value, str)
    if shape == "str?":
        return value is None or isinstance(value, str)
    if shape == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if shape == "bool":
        return isinstance(value, bool)
    if shape == "[str]":
        return isinstance(value, list) and all(isinstance(item, str) for item in value)
    raise ValueError(shape)


def field_problems(row: dict, allow_missing: frozenset = frozenset()) -> list[str]:
    """Missing, unknown and ill-shaped fields of one record. A field named
    in ``allow_missing`` as ``"type.field"`` may be absent."""

    kind = row.get("type")
    spec = FIELDS.get(kind)
    if spec is None:
        return [f"unknown record type {kind!r}"]
    problems = []
    missing = sorted(name for name in set(spec) - set(row) if f"{kind}.{name}" not in allow_missing)
    extra = sorted(set(row) - set(spec))
    if missing:
        problems.append(f"{kind}: missing field(s) {missing}")
    if extra:
        problems.append(f"{kind}: unknown field(s) {extra}")
    for name, shape in spec.items():
        if name in row and not shape_ok(row[name], shape):
            problems.append(f"{kind}: field {name!r} has value {row[name]!r}, expected {shape}")
    return problems


# Reading.

def shard_paths(source: Path) -> list[Path]:
    """The shard files of an extract: a manifest file, a directory (its
    manifest.json if it has one, else its extract-*.jsonl[.gz] files in
    name order) or a single .jsonl / .jsonl.gz file."""

    source = Path(source)
    if source.is_dir():
        manifest = source / "manifest.json"
        if manifest.exists():
            return shard_paths(manifest)
        found = sorted(source.glob("extract-*.jsonl.gz")) + sorted(source.glob("extract-*.jsonl"))
        return sorted(found, key=lambda path: path.name)
    if source.name.endswith(".json"):
        manifest = json.loads(source.read_text(encoding="utf-8"))
        return [source.parent / shard["path"] for shard in manifest["shards"]]
    return [source]


def read_bytes(path: Path) -> bytes:
    data = Path(path).read_bytes()
    return gzip.decompress(data) if path.name.endswith(".gz") else data


def iter_lines(source: Path) -> Iterator[bytes]:
    """Every line of an extract, newline included, in stream order."""

    for path in shard_paths(source):
        data = read_bytes(path)
        start = 0
        while start < len(data):
            end = data.find(b"\n", start)
            if end < 0:
                yield data[start:]
                break
            yield data[start:end + 1]
            start = end + 1


def iter_rows(source: Path) -> Iterator[dict]:
    for line in iter_lines(source):
        yield json.loads(line)


def iter_files(source: Path) -> Iterator[tuple[dict | None, str | None, dict[str, list[dict]]]]:
    """``(header, file name, rows by type)`` per file, in stream order. The
    header comes with the first file (and alone, with ``None``, for an
    extract that has no files)."""

    header = None
    current = None
    rows: dict[str, list[dict]] = {}
    for row in iter_rows(source):
        if row.get("type") == "header":
            header = row
            continue
        if row.get("file") != current:
            if current is not None:
                yield header, current, rows
            current, rows = row.get("file"), {}
        rows.setdefault(row.get("type"), []).append(row)
    if current is not None:
        yield header, current, rows
    elif header is not None:
        yield header, None, {}


# Writing.

def write_shards(lines: Iterable[bytes], out_dir: Path, header: dict, limit: int = SHARD_LIMIT) -> dict:
    """Write lines (the header line first, then records in stream order) to
    gzip shards of at most ``limit`` uncompressed bytes, and return the
    manifest (also written as ``out_dir/manifest.json``). Old shards in
    ``out_dir`` are removed first, so a shorter run leaves none behind."""

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("extract-*.jsonl*"):
        old.unlink()
    shards: list[dict] = []
    rows_by_type: dict[str, int] = {}
    buffer: list[bytes] = []
    size = 0
    first_file = last_file = None

    def flush() -> None:
        nonlocal buffer, size, first_file, last_file
        if not buffer:
            return
        data = b"".join(buffer)
        packed = gzip.compress(data, compresslevel=9, mtime=0)
        path = out_dir / SHARD_NAME.format(len(shards))
        path.write_bytes(packed)
        shards.append({
            "path": path.name,
            "rows": len(buffer),
            "jsonl_bytes": len(data),
            "jsonl_sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(packed),
            "sha256": hashlib.sha256(packed).hexdigest(),
            "first_file": first_file,
            "last_file": last_file,
        })
        buffer, size, first_file, last_file = [], 0, None, None

    for line in lines:
        if buffer and size + len(line) > limit:
            flush()
        row_type, row_file = _type_and_file(line)
        rows_by_type[row_type] = rows_by_type.get(row_type, 0) + 1
        if row_file is not None:
            first_file = first_file or row_file
            last_file = row_file
        buffer.append(line)
        size += len(line)
    flush()
    manifest = {
        "format": MANIFEST_FORMAT,
        "version": VERSION,
        "parser": header["parser"],
        "parser_revision": header["parser_revision"],
        "corpus_files": header["corpus_files"],
        "rows": sum(rows_by_type.values()),
        "rows_by_type": dict(sorted(rows_by_type.items())),
        "encoding": "gzip, UTF-8 JSON Lines",
        "shard_limit_bytes": limit,
        "shards": shards,
        "notice": NOTICE,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def _type_and_file(line: bytes) -> tuple[str, str | None]:
    row = json.loads(line)
    return row.get("type"), row.get("file")


# Validation.

class Validator:
    """Checks a stream of lines against the spec, one file at a time.

    ``feed`` takes lines in stream order; ``finish`` returns the problems
    found (each a string) and the row counts by type. Problems are capped at
    ``limit`` (the count of all problems is still kept).
    """

    def __init__(self, limit: int = 200, allow_missing: frozenset = frozenset()):
        self.limit = limit
        self.allow_missing = frozenset(allow_missing)
        self.problems: list[str] = []
        self.problem_count = 0
        self.counts: dict[str, int] = {}
        self.header: dict | None = None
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
        bad = field_problems(row, self.allow_missing)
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
            return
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
        for item in rows.get("ref", []):
            if item["ref_id"] is not None and not has(item["ref_id"], {item["kind"]}):
                self.problem(f"{name}: ref {item['ordinal']} ref_id {item['ref_id']} has no id row of kind {item['kind']}")
            if item["site_id"] is not None and not has(item["site_id"], target=True):
                self.problem(f"{name}: ref {item['ordinal']} site_id {item['site_id']} is not a target id")
        for item in rows.get("note", []):
            if item["id"] is not None and not has(item["id"], {"history-note"}):
                self.problem(f"{name}: note {item['ordinal']} id {item['id']} has no history-note id row")
            if item["provision_id"] is not None and not has(item["provision_id"], {"prov"}):
                self.problem(f"{name}: note {item['ordinal']} provision_id {item['provision_id']} is not a prov id")
        for item in rows.get("lang", []):
            if item["id"] is not None and not has(item["id"]):
                self.problem(f"{name}: lang {item['ordinal']} id {item['id']} has no id row")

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
    if manifest.get("format") != MANIFEST_FORMAT or manifest.get("version") != VERSION:
        problems.append("manifest: wrong format or version")
    rows = 0
    by_type: dict[str, int] = {}
    header = None
    for shard in manifest.get("shards", []):
        path = manifest_path.parent / shard["path"]
        if not path.exists():
            problems.append(f"{shard['path']}: missing")
            continue
        data = read_bytes(path)
        lines = data.splitlines(keepends=True)
        if len(lines) != shard["rows"]:
            problems.append(f"{shard['path']}: {len(lines)} rows, manifest says {shard['rows']}")
        if hashlib.sha256(data).hexdigest() != shard["jsonl_sha256"] or len(data) != shard["jsonl_bytes"]:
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
        if files and (files[0] != shard.get("first_file") or files[-1] != shard.get("last_file")):
            problems.append(f"{shard['path']}: first or last file does not match the manifest")
        rows += len(lines)
    if rows != manifest.get("rows"):
        problems.append(f"manifest: rows {manifest.get('rows')} but shards hold {rows}")
    if dict(sorted(by_type.items())) != manifest.get("rows_by_type"):
        problems.append("manifest: rows_by_type does not match the shards")
    if header is not None:
        for key in ("parser", "parser_revision", "corpus_files"):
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
