"""The canonical extract format, ``nzlaw-extract`` version 3.

``docs/EXTRACT-FORMAT.md`` is the spec. This module holds what the
emitter (``tools/extract.py``), the validator (``tools/extract_check.py``,
with ``extract_validate``), the comparison
(``docs/review/compare_extracts.py``) and the recount
(``tools/extract_recount.py``) share: the fields of each record type in
each version, a record's projection to an earlier version, the canonical
serialization of a line, the sort order, reading an extract (a manifest, a
directory of shards, or one file) and writing shards with their manifest.
It decides the bytes of an extract, so its hash is part of the extract's
``parser_revision``; the checks live in ``extract_validate``.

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
VERSION = 3
# Version 2 adds ``non_operative`` to provision and ref records (queue 06
# addendum A6 item 4). Version 3 adds the target facts a recount needs
# (queue 12): the instrument's status on file records, each id's status and
# scope, and an extref's citation titles. The validator and the comparison
# still read versions 1 and 2, and the emitter writes them as projections.
VERSIONS = (1, 2, 3)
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
# Version 3. An id's scope: the instrument's own operative text, non-operative
# matter, or other non-host text (quoted or amending text, notes...). An
# instrument's status, read from its root (``date.terminated``, ``stage``).
SCOPES = ("host", "non-operative", "non-host")
INSTRUMENT_STATUSES = ("in-force", "repealed", "not-in-force")
# The amendment-schedule groups: the instrument's own structure, though the
# text they hold is amending text, so their scope has a rule of its own.
AMEND_GROUP_KINDS = frozenset({"schedule.amendments.group1", "schedule.amendments.group2",
                               "schedule.amendments.group3"})

# Field value shapes: "str", "str?" (string or null), "int", "bool",
# "[str]" (list of strings), or a tuple of allowed values.
COMMON = {"type": "str", "file": "str", "ordinal": "int"}
FIELDS_V1: dict[str, dict] = {
    "header": {"type": "str", "format": (FORMAT,), "version": (1,), "parser": "str",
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
# Version 2: ``non_operative`` is true for a provision or reference in
# non-operative matter (a convention's end matter, a signature block, a
# provision marked skeleton="yes", struck-out words); never with ``host``.
FIELDS_V2: dict[str, dict] = {
    **FIELDS_V1,
    "header": {**FIELDS_V1["header"], "version": (2,)},
    "provision": {**FIELDS_V1["provision"], "non_operative": "bool"},
    "ref": {**FIELDS_V1["ref"], "non_operative": "bool"},
}
# Version 3: the target facts. ``file.status`` is the instrument's status
# (null for a refused file); ``id.status`` and ``id.scope`` say what a
# reference that names the id lands on; ``ref.citation_titles`` holds the
# leg-title hrefs of the New Zealand citation around an extref ([] for every
# other reference). Every version 2 field is kept as it was.
FIELDS_V3: dict[str, dict] = {
    **FIELDS_V2,
    "header": {**FIELDS_V2["header"], "version": (3,)},
    "file": {**FIELDS_V2["file"], "status": INSTRUMENT_STATUSES + (None,)},
    "id": {**FIELDS_V2["id"], "status": STATUSES, "scope": SCOPES},
    "ref": {**FIELDS_V2["ref"], "citation_titles": "[str]"},
}
# The current version's fields.
FIELDS = FIELDS_V3
FIELDS_BY_VERSION = {1: FIELDS_V1, 2: FIELDS_V2, 3: FIELDS_V3}


def project(row: dict, version: int) -> dict:
    """A record in an earlier ``version`` of the format: the fields that
    version has, in the same values, and a header that declares it. Every
    later version only adds fields, so this is how a version 3 extract is
    read by a tool written for version 1 or 2, and how the emitter writes
    those versions."""

    fields = FIELDS_BY_VERSION[version].get(row.get("type"))
    if fields is None:
        return dict(row)
    out = {key: value for key, value in row.items() if key in fields}
    if row.get("type") == "header":
        out["version"] = version
    return out


def version_of(header: dict | None) -> int:
    """The format version a header declares; the current one if it declares
    none this module knows (the header's own field check reports that)."""

    version = None if header is None else header.get("version")
    return version if type(version) is int and version in FIELDS_BY_VERSION else VERSION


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


def field_problems(row: dict, allow_missing: frozenset = frozenset(), version: int = VERSION) -> list[str]:
    """Missing, unknown and ill-shaped fields of one record, in a format
    ``version``. A field named in ``allow_missing`` as ``"type.field"`` may
    be absent."""

    kind = row.get("type")
    spec = FIELDS_BY_VERSION[version].get(kind)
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
        "version": header["version"],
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

