"""Check the v1 contract on each input before attributing any differences."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.extract_compare import compare
from verify.extract_io import Shards, encode, read_rows


class ContractTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.source = self.folder / "extract"
        self.path = self.source / "manifest.json"
        self.out = self.folder / "diff"
        self.header = dict(type="header", format="nzlaw-extract", version=1, parser="astra",
                           parser_revision="test", corpus_files=1)
        self.file = dict(type="file", ordinal=1, file="a.xml", work="a", root="act", root_id=None,
                         root_lang=None, lang="en-NZ", accepted=True, reasons=[])
        writer = Shards(self.source)
        writer.add(self.header)
        writer.add(self.file)
        writer.finish({})

    def test_manifest_keys_on_both_inputs(self):
        saved = self.path.read_bytes()
        good = self.folder / "good.jsonl"
        good.write_bytes(encode(self.header) + encode(self.file))
        for part in ("top", "shard", "rows_by_type"):
            for remove in (False, True):
                data = json.loads(saved)
                node = {"top": data, "shard": data["shards"][0], "rows_by_type": data["rows_by_type"]}[part]
                fields = list(node) if remove else ["unexpected_field"]
                for field in fields:
                    if remove:
                        value = node.pop(field)
                    else:
                        node[field] = 0
                    self.path.write_text(json.dumps(data))
                    for left, right in ((good, self.source), (self.path, good)):
                        with self.subTest(part=part, field=field, left=left):
                            with self.assertRaisesRegex(ValueError, "Field name mismatch.*" + field):
                                compare(left, right, self.out)
                            self.assertFalse(self.out.exists())
                    if remove:
                        node[field] = value

    def test_file_lang_is_required_and_compared(self):
        bad = self.folder / "other.jsonl"
        bad.write_bytes(encode(self.header) + encode(dict(self.file, lang="mi-NZ")))
        result = compare(bad, self.path, self.out)
        self.assertEqual(result["fields_changed"]["file metadata differs"], {"lang": 1})
        del self.file["lang"]
        bad.write_bytes(encode(self.header) + encode(self.file))
        with self.assertRaisesRegex(ValueError, "Field name mismatch.*lang"):
            compare(bad, bad, self.out)

    def test_bad_bounds_size_totals_and_header(self):
        saved = self.path.read_bytes()
        for field, value in (("first_file", "wrong"), ("last_file", "wrong"), ("jsonl_bytes", 1),
                             ("parser_revision", "wrong"), ("rows", 3), ("rows_by_type", 2)):
            data = json.loads(saved)
            if field == "rows_by_type":
                data[field]["file"] = value
            else:
                (data if field in data else data["shards"][0])[field] = value
            self.path.write_text(json.dumps(data))
            with self.subTest(field=field), self.assertRaises(ValueError):
                list(read_rows(self.source))

    def test_shard_limit_counts_utf8_bytes_without_a_family_break(self):
        out = self.folder / "limit"
        writer = Shards(out)
        writer.add(self.header)
        writer.add(self.file)
        row = dict(self.file, file="b.xml", work="ā")
        row["work"] += "x" * (1_000_000 - len(writer.buffer) - len(encode(row)))
        writer.add(row)
        writer.add(dict(self.file, file="c.xml"))
        writer.finish({})
        self.assertEqual(len(writer.pages), 2)
        page = writer.pages[0]
        self.assertEqual((page["first_file"], page["last_file"], page["jsonl_bytes"]),
                         ("a.xml", "b.xml", 1_000_000))
        self.assertEqual(len(list(read_rows(out))), 4)
