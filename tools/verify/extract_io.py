"""Deterministic, bounded UTF-8 JSON Lines pages for structural extracts and diffs."""
import gzip
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from verify.corpus import NOTICE

LIMIT = 990_000
RELEASE = Path(__file__).resolve().parents[2] / "results/astra"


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
    if len(raw) != info["bytes"] or len(raw) >= 1_000_000 or digest(raw) != info["sha256"]:
        raise ValueError("Bad shard checksum or size " + path.name)
    data = gzip.decompress(raw)
    verify_page(data, info)
    return data


def verify_page(data, info):
    if (digest(data) != info["jsonl_sha256"] or len(data) > LIMIT or not data.endswith(b"\n")
            or data.count(b"\n") != info["rows"]):
        raise ValueError("Bad JSONL bytes or row count " + info["path"])


def metadata(directory, name, value, check):
    path = directory / name
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if len(data) >= 1_000_000:
        raise ValueError("Oversized " + name)
    if check:
        if path.read_bytes() != data:
            raise ValueError("Changed " + name)
    else:
        path.write_bytes(data)


class Shards:
    """Cut at line boundaries, also starting a fresh shard for each file family."""
    def __init__(self, directory, name="extract", check=False, stream=None):
        self.directory, self.name, self.check = directory, name, check
        self.stream = stream
        self.store = not directory.resolve().is_relative_to(RELEASE)
        self.manifest = name + "-manifest.json"
        self.counts = Counter()
        self.pages = []
        self.buffer = bytearray()
        self.prefix = None
        self.rows = 0
        if check:
            self.saved = json.loads((directory / self.manifest).read_bytes())["shards"]
        else:
            directory.mkdir(parents=True, exist_ok=True)

    def add(self, row):
        data = encode(row)
        if len(data) > LIMIT:
            raise ValueError("Oversized single record")
        prefix = row.get("file", "").split("_")[0]
        if len(self.buffer) + len(data) > LIMIT or (self.prefix and prefix != self.prefix):
            self.flush()
        self.prefix = prefix
        self.counts[row["type"]] += 1
        self.buffer.extend(data)
        self.rows += 1

    def flush(self):
        if not self.rows:
            return
        index = len(self.pages)
        name = f"{self.name}-{index:05}.jsonl.gz"
        path = self.directory / name
        if self.check:
            # The portable contract is the uncompressed hash and line count.
            # If a complete gzip copy is present, also verify its stored bytes.
            if index >= len(self.saved):
                raise ValueError("Missing shard " + name)
            info = self.saved[index]
            verify_page(self.buffer, info)
            if info["path"] != name or (path.exists() and unpack(path, info) != self.buffer):
                raise ValueError("Changed shard " + name)
        else:
            raw = compress(self.buffer)
            if len(raw) >= 1_000_000:
                raise ValueError("Oversized shard " + name)
            if self.store:
                path.write_bytes(raw)
            info = dict(path=name, rows=self.rows, bytes=len(raw), sha256=digest(raw),
                        jsonl_sha256=digest(self.buffer))
        if self.stream is not None:
            self.stream.write(self.buffer)
        self.pages.append(info)
        self.buffer.clear()
        self.rows = 0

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
        metadata(self.directory, self.manifest, manifest, self.check)
        metadata(self.directory, self.name + "-summary.json",
                 dict(notice=NOTICE, rows=self.counts, **summary), self.check)


def read_rows(source, stream=None):
    """Read JSONL or a manifest, optionally verifying a regenerated stream against it."""
    if source.is_dir():
        source = source / "extract-manifest.json"
    if source.name.endswith("-manifest.json"):
        manifest = json.loads(source.read_bytes())
        rows = 0
        seen = set()
        for info in manifest["shards"]:
            name = info["path"]
            if Path(name).name != name or name in seen:
                raise ValueError("Invalid or repeated shard name")
            seen.add(name)
            if stream is None:
                data = unpack(source.parent / name, info)
            else:
                data = bytearray()
                for _ in range(info["rows"]):
                    line = stream.readline(LIMIT + 1 - len(data))
                    if not line or len(data) + len(line) > LIMIT:
                        raise ValueError("Truncated or oversized JSONL page " + name)
                    data.extend(line)
                verify_page(data, info)
            rows += info["rows"]
            for line in io.BytesIO(data):
                yield json.loads(line)
        if rows != manifest["rows"] or (stream is not None and stream.read(1)):
            raise ValueError("Wrong manifest row count")
    else:
        with (gzip.open if source.suffix == ".gz" else open)(source, "rb") as stream:
            for line in stream:
                yield json.loads(line)
