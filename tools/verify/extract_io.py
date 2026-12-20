"""Deterministic, bounded UTF-8 JSON Lines pages for structural extracts and diffs."""
import gzip
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from verify.corpus import NOTICE

LIMIT = 1_000_000
RELEASE = Path(__file__).resolve().parents[2] / "results/astra"
TYPES = {"header", "file", "id", "lang", "note", "provision", "ref"}
IDENTITY = ("version", "parser", "parser_revision", "corpus_files")
FORMAT = dict(format="nzlaw-extract-manifest", encoding="gzip, UTF-8 JSON Lines",
              shard_limit_bytes=LIMIT, notice=NOTICE)
PAGE_FIELDS = {"path", "rows", "bytes", "sha256", "jsonl_sha256"}
BOUNDS = {"first_file", "last_file", "jsonl_bytes"}


def validate_fields(row, expected, location):
    if not isinstance(row, dict):
        raise ValueError(f"Expected a JSON object at {location}")
    if row.keys() != expected:
        missing = sorted(expected - row.keys())
        extra = sorted(row.keys() - expected)
        raise ValueError(f"Field name mismatch at {location}, missing {missing}, unexpected {extra}")


def load_manifest(path):
    manifest = json.loads(path.read_bytes())
    diff = path.name == "diff-manifest.json"
    keys = {"rows", "shards", "encoding", "notice"}
    if not diff:
        keys.update(FORMAT, IDENTITY, {"rows_by_type"})
    validate_fields(manifest, keys, path)
    if not diff:
        validate_fields(manifest["rows_by_type"], TYPES, f"{path} rows_by_type")
        if (type(manifest["version"]) is not int or manifest["version"] not in (1, 2)
                or any(manifest[k] != value for k, value in FORMAT.items())):
            raise ValueError(f"Wrong extract manifest format in {path}")
    if not isinstance(manifest["shards"], list):
        raise ValueError(f"Expected a list of shards in {path}")
    prefix = "diff" if diff else "extract"
    for i, info in enumerate(manifest["shards"]):
        validate_fields(info, PAGE_FIELDS if diff else PAGE_FIELDS | BOUNDS, f"{path} shards[{i}]")
        if info["path"] != f"{prefix}-{i:05}.jsonl.gz" or info["rows"] <= 0:
            raise ValueError(f"Invalid shard name or row count in {path} shards[{i}]")
    return manifest


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(row):
    return (json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()


def compress(data):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", filename="", mtime=0, compresslevel=6) as stream:
        stream.write(data)
    return buf.getvalue()


def unpack(path, info):
    raw = path.read_bytes()
    if len(raw) != info["bytes"] or digest(raw) != info["sha256"]:
        raise ValueError("Bad shard checksum or size " + path.name)
    data = gzip.decompress(raw)
    verify_page(data, info)
    return data


def verify_page(data, info):
    if (digest(data) != info["jsonl_sha256"] or not data.endswith(b"\n")
            or len(data) != info.get("jsonl_bytes", len(data))
            or (len(data) > LIMIT and info["rows"] != 1)
            or data.count(b"\n") != info["rows"]):
        raise ValueError("Bad JSONL bytes or row count " + info["path"])


def metadata(directory, name, value, check):
    path = directory / name
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if len(data) >= LIMIT:
        raise ValueError("Oversized " + name)
    if check:
        if path.read_bytes() != data:
            raise ValueError("Changed " + name)
    else:
        path.write_bytes(data)


class Shards:
    """Cut canonical extracts by uncompressed size. Keep the private diff layout separate."""
    def __init__(self, directory, name="extract", check=False, stream=None):
        self.directory, self.name, self.check = directory, name, check
        self.stream = stream
        self.store = not directory.resolve().is_relative_to(RELEASE)
        self.extract = name == "extract"
        self.manifest = "manifest.json" if self.extract else "diff-manifest.json"
        self.counts = Counter()
        self.pages = []
        self.buffer = bytearray()
        self.first = self.last = None
        self.rows = 0
        if check:
            self.saved = load_manifest(directory / self.manifest)["shards"]
        else:
            directory.mkdir(parents=True, exist_ok=True)

    def add(self, row):
        data = encode(row)
        filename = row.get("file")
        if self.extract:
            if row["type"] == "header":
                self.identity = {k: row[k] for k in IDENTITY}
            if len(self.buffer) + len(data) > LIMIT:
                self.flush()
        elif (len(self.buffer) + len(data) > 990_000 or
              (self.last and filename.split("_")[0] != self.last.split("_")[0])):
            self.flush()
        self.first = self.first or filename
        self.last = filename
        self.counts[row["type"]] += 1
        self.buffer.extend(data)
        self.rows += 1

    def flush(self):
        if not self.rows:
            return
        index = len(self.pages)
        name = f"{self.name}-{index:05}.jsonl.gz"
        path = self.directory / name
        bounds = (dict(jsonl_bytes=len(self.buffer), first_file=self.first, last_file=self.last)
                  if self.extract else {})
        if self.check:
            # Check stored gzip bytes only when present. Recompression varies with zlib.
            if index >= len(self.saved):
                raise ValueError("Missing shard " + name)
            info = self.saved[index]
            verify_page(self.buffer, info)
            if any(info[k] != v for k, v in bounds.items()) or (path.exists() and unpack(path, info) != self.buffer):
                raise ValueError("Changed shard " + name)
        else:
            raw = compress(self.buffer)
            if self.store:
                path.write_bytes(raw)
            info = dict(path=name, rows=self.rows, bytes=len(raw), sha256=digest(raw),
                        jsonl_sha256=digest(self.buffer), **bounds)
        if self.stream is not None:
            self.stream.write(self.buffer)
        self.pages.append(info)
        self.buffer.clear()
        self.rows = 0
        self.first = self.last = None

    def finish(self, summary):
        self.flush()
        names = {p["path"] for p in self.pages}
        stored = {p.name for p in self.directory.glob(self.name + "-*.jsonl.gz")}
        with_pages = bool(stored) if self.check else self.store
        expected = names if with_pages else set()
        if expected != stored:
            raise ValueError("Unexpected shards in " + str(self.directory))
        manifest = dict(notice=NOTICE, encoding="gzip / UTF-8 JSON Lines",
                        rows=sum(self.counts.values()), shards=self.pages)
        if self.extract:
            manifest.update(FORMAT, **self.identity, rows_by_type={k: self.counts[k] for k in TYPES})
        metadata(self.directory, self.manifest, manifest, self.check)
        metadata(self.directory, self.name + "-summary.json",
                 dict(notice=NOTICE, rows=self.counts, **summary), self.check)


def read_rows(source, stream=None):
    """Read JSONL or a manifest, optionally verifying a regenerated stream against it."""
    if source.is_dir():
        source = source / "manifest.json"
    if source.suffix != ".json":
        with (gzip.open if source.suffix == ".gz" else open)(source, "rb") as raw:
            for line in raw:
                yield json.loads(line)
        return
    manifest = load_manifest(source)
    extract = "rows_by_type" in manifest
    counts = Counter()
    for info in manifest["shards"]:
        name = info["path"]
        if stream is None:
            data = unpack(source.parent / name, info)
        else:
            data = bytearray()
            limit = info.get("jsonl_bytes", LIMIT)
            for _ in range(info["rows"]):
                line = stream.readline(limit + 1 - len(data))
                if not line or len(data) + len(line) > limit:
                    raise ValueError("Truncated or oversized JSONL page " + name)
                data.extend(line)
            verify_page(data, info)
        first = last = None
        for line in io.BytesIO(data):
            row = json.loads(line)
            yield row
            counts[row["type"]] += 1
            if extract:
                if row["type"] == "header":
                    if any(row[k] != manifest[k] for k in IDENTITY):
                        raise ValueError("Header disagrees with manifest " + name)
                else:
                    first = first or row["file"]
                    last = row["file"]
        if extract and (first, last) != (info["first_file"], info["last_file"]):
            raise ValueError("Wrong file range " + name)
    if (sum(counts.values()) != manifest["rows"] or (stream is not None and stream.read(1))
            or (extract and any(counts[k] != v for k, v in manifest["rows_by_type"].items()))):
        raise ValueError("Wrong manifest row count")
