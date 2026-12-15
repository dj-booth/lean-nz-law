"""Deterministic, bounded UTF-8 JSON Lines pages for structural extracts and diffs."""
import gzip
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from verify.corpus import NOTICE

LIMIT = 990_000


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
    if (digest(data) != info["jsonl_sha256"] or len(data) > LIMIT or not data.endswith(b"\n")
            or data.count(b"\n") != info["rows"]):
        raise ValueError("Bad JSONL bytes or row count " + path.name)
    return data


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
    def __init__(self, directory, name="extract", check=False):
        self.directory, self.name, self.check = directory, name, check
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
            # zlib implementations may differ. Check the saved compressed hash
            # and require exact equality of every regenerated UTF-8 byte.
            if index >= len(self.saved):
                raise ValueError("Missing shard " + name)
            info = self.saved[index]
            if info["path"] != name or unpack(path, info) != self.buffer:
                raise ValueError("Changed shard " + name)
        else:
            raw = compress(self.buffer)
            if len(raw) >= 1_000_000:
                raise ValueError("Oversized shard " + name)
            path.write_bytes(raw)
            info = dict(path=name, rows=self.rows, bytes=len(raw), sha256=digest(raw),
                        jsonl_sha256=digest(self.buffer))
        self.pages.append(info)
        self.buffer.clear()
        self.rows = 0

    def finish(self, summary):
        self.flush()
        names = {p["path"] for p in self.pages}
        if names != {p.name for p in self.directory.glob(self.name + "-*.jsonl.gz")}:
            raise ValueError("Unexpected shards in " + str(self.directory))
        manifest = dict(notice=NOTICE, encoding="gzip / UTF-8 JSON Lines",
                        rows=sum(self.counts.values()), shards=self.pages)
        metadata(self.directory, self.manifest, manifest, self.check)
        metadata(self.directory, self.name + "-summary.json",
                 dict(notice=NOTICE, rows=self.counts, **summary), self.check)


def read_rows(source):
    """Read a plain or gzipped stream, a shard directory or its manifest."""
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
            data = unpack(source.parent / name, info)
            rows += info["rows"]
            for line in io.BytesIO(data):
                yield json.loads(line)
        if rows != manifest["rows"]:
            raise ValueError("Wrong manifest row count")
    else:
        with (gzip.open if source.suffix == ".gz" else open)(source, "rb") as stream:
            for line in stream:
                yield json.loads(line)
