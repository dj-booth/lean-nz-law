"""The canonical extract (queue 07 items 1 and 2): the validator against the
spec's golden example and its mutations, and shards with their manifest."""

from __future__ import annotations

import gzip
import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import extract_check  # noqa: E402
from nzlaw.extract_format import (  # noqa: E402
    Validator,
    canonical_line,
    check_manifest,
    iter_lines,
    write_shards,
)

GOLDEN = ROOT / "tests" / "golden" / "extract"
EXAMPLE = GOLDEN / "example.jsonl"


def problems_of(lines: list[bytes]) -> list[str]:
    validator = Validator(limit=1000)
    for line in lines:
        validator.feed(line)
    found, _ = validator.finish()
    return found


def example_rows() -> list[dict]:
    return [json.loads(line) for line in EXAMPLE.read_bytes().splitlines()]


def lines_of(rows: list[dict]) -> list[bytes]:
    return [canonical_line(row) for row in rows]


class ValidatorTests(unittest.TestCase):
    def test_the_golden_example_is_valid(self):
        self.assertEqual(problems_of(EXAMPLE.read_bytes().splitlines(keepends=True)), [])
        with redirect_stdout(io.StringIO()) as out:
            code = extract_check.main([str(EXAMPLE)])
        self.assertEqual(code, 0)
        summary = json.loads(out.getvalue())
        self.assertEqual(summary["rows_by_type"],
                         {"file": 2, "header": 1, "id": 8, "lang": 2, "note": 1, "provision": 5, "ref": 2})

    def assertCaught(self, rows: list[dict], fragment: str, raw: list[bytes] | None = None):
        found = problems_of(raw if raw is not None else lines_of(rows))
        self.assertTrue(any(fragment in text for text in found), f"{fragment!r} not in {found}")

    def test_each_break_is_caught(self):
        rows = example_rows()
        spaced = [line.replace(b'","', b'", "', 1) for line in lines_of(rows)]
        self.assertCaught(rows, "canonical form", raw=spaced)

        def changed(index: int, **fields) -> list[dict]:
            copy = [dict(row) for row in rows]
            copy[index].update(fields)
            for key, value in list(copy[index].items()):
                if value is KeyError:
                    del copy[index][key]
            return copy

        ids = [n for n, row in enumerate(rows) if row["type"] == "id"]
        provisions = [n for n, row in enumerate(rows) if row["type"] == "provision"]
        refs = [n for n, row in enumerate(rows) if row["type"] == "ref"]
        notes = [n for n, row in enumerate(rows) if row["type"] == "note"]
        self.assertCaught(changed(ids[1], kind=KeyError), "missing field")
        self.assertCaught(changed(ids[1], text="body text"), "unknown field")
        self.assertCaught(changed(ids[1], ordinal=9), "out of order")
        self.assertCaught(changed(ids[2], **{"class": "non-target"}), "has class non-target")
        self.assertCaught(changed(0, version=True), "field 'version'")
        self.assertCaught(changed(0, corpus_files=3), "corpus_files")
        self.assertCaught(changed(provisions[0], id="EX2"), "no target id row of kind prov")
        self.assertCaught(changed(provisions[1], path=["1", "2"]), "does not end in its label")
        self.assertCaught(changed(refs[0], site_id="EX2"), "is not a target id")
        self.assertCaught(changed(notes[0], provision_id="EX6"), "is not a prov id")
        self.assertCaught(changed(provisions[2], status="gone"), "field 'status'")
        swapped = list(rows)
        swapped[ids[0]], swapped[ids[1]] = swapped[ids[1]], swapped[ids[0]]
        self.assertCaught(swapped, "out of order")
        # A refused file has only its file record.
        refused = rows + [{"type": "id", "file": "example-refused.xml", "ordinal": 1, "id": "EX20", "kind": "act",
                           "class": "target"}]
        self.assertCaught(refused, "refused, but has ['id'] records")
        self.assertCaught(rows[1:], "the first line is not a header")

    def test_shards_and_manifest_round_trip(self):
        rows = example_rows()
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "x"
            manifest = write_shards(lines_of(rows), out, rows[0], limit=700)
            self.assertGreater(len(manifest["shards"]), 2)
            self.assertEqual(manifest["rows"], len(rows))
            self.assertTrue(all(shard["jsonl_bytes"] <= 700 for shard in manifest["shards"]))
            self.assertEqual(check_manifest(out / "manifest.json"), [])
            self.assertEqual(list(iter_lines(out)), lines_of(rows))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(extract_check.main([str(out / "manifest.json")]), 0)
            # Tampering with one shard is caught by its hash and row count.
            shard = out / manifest["shards"][1]["path"]
            data = gzip.decompress(shard.read_bytes())
            shard.write_bytes(gzip.compress(data.replace(b'"EX', b'"XX', 1), mtime=0))
            self.assertTrue(any("do not match" in text for text in check_manifest(out / "manifest.json")))
            # The same lines give the same bytes again.
            again = Path(tmp) / "y"
            write_shards(lines_of(rows), again, rows[0], limit=700)
            write_shards(lines_of(rows), out, rows[0], limit=700)
            self.assertEqual([p.read_bytes() for p in sorted(out.iterdir())],
                             [p.read_bytes() for p in sorted(again.iterdir())])


if __name__ == "__main__":
    unittest.main()
