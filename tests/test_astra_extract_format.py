"""Check the versioned contract on each input before attributing any differences."""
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

    def test_host_scope_requires_source_evidence_and_matching_identity(self):
        xml = self.folder / "xml"
        xml.mkdir()
        (xml / "a.xml").write_text('<act><intref/><signature-block><intref id="x"/></signature-block></act>')
        ref = dict(type="ref", file="a.xml", ordinal=1, kind="intref", href=None,
                   site_id=None, ref_id=None, site_status="live", host=False)
        rows = [ref, dict(ref, ordinal=2, ref_id="x")]
        left, right = self.folder / "left.jsonl", self.folder / "right.jsonl"
        right.write_bytes(b"".join(map(encode, [self.header, self.file] + rows)))
        for ident, expected in (("x", 1), ("y", 0)):
            rows[1]["ref_id"] = ident
            left.write_bytes(b"".join(map(encode, [self.header, self.file] +
                                           [dict(r, host=True) for r in rows])))
            result = compare(left, right, self.out, corpus=self.folder)
            self.assertEqual(result["cause"]["scope-choice"], expected)
            self.assertEqual(result["cause_by_class"]["ref host differs"]["true-disagreement"], 2 - expected)
            if expected:
                self.assertEqual(result["non-operative"], {"signature-block": {"ref": 1}})
            else:
                self.assertNotIn("non-operative", result)
            self.assertEqual(compare(left, right, self.out)["cause"]["scope-choice"], 0)

    def test_v2_corpus_replays_same_saved_summary(self):
        xml = self.folder / "xml"
        xml.mkdir()
        (xml / "a.xml").write_text("<act/>")
        source = self.folder / "v2.jsonl"
        source.write_bytes(encode(dict(self.header, version=2)) + encode(self.file))
        saved = compare(source, source, self.out)
        replay = compare(source, source, self.out, check=True, corpus=self.folder)
        self.assertNotIn("non-operative", replay)
        self.assertEqual(saved, replay)

    def test_v2_contract_and_independent_flag_difference(self):
        left, right = self.folder / "a", self.folder / "b"
        ref = dict(type="ref", file="a.xml", ordinal=1, kind="intref", href=None,
                   site_id=None, ref_id=None, site_status="live", host=False)
        prefix = encode(dict(self.header, version=2)) + encode(self.file)
        left.write_bytes(prefix + encode(dict(ref, non_operative=True)))
        right.write_bytes(prefix + encode(dict(ref, non_operative=False)))
        result = compare(left, right, self.out)
        self.assertEqual(result["counts_all"]["ref non_operative differs"], 1)
        self.assertEqual(result["cause"]["true-disagreement"], 1)
        for bad in (ref, dict(ref, non_operative=1), dict(ref, non_operative=True, host=True)):
            right.write_bytes(prefix + encode(bad))
            with self.assertRaisesRegex(ValueError, "non_operative"):
                compare(left, right, self.out)
        with self.assertRaisesRegex(ValueError, "different extract versions"):
            compare(self.path, left, self.out)
        manifest = json.loads(self.path.read_bytes())
        manifest["version"] = 2
        self.path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, "Header disagrees"):
            list(read_rows(self.path))

    def test_direct_v2_release(self):
        release = ROOT / "results/astra"
        data = json.loads((release / "extract/extract-summary.json").read_bytes())
        report = json.loads((release / "extract-direct-v2/diff-summary.json").read_bytes())
        injected = json.loads((release / "extract-direct-v2/control.json").read_bytes())
        self.assertEqual(report["astra"], data["header"])
        self.assertEqual(injected["source"], report["astra"])
        self.assertEqual(report["claude"]["version"], 2)
        self.assertEqual(report["agreement"]["representation"], 8890)
        self.assertEqual(sum(report["counts_all"].values()), 0)
        self.assertEqual(injected["cause"]["true-disagreement"], 29)
        for record, total in (("provision", 2726), ("ref", 447)):
            self.assertEqual(sum(data["non_operative_" + record].values()), total)
            self.assertEqual(sum(sum(data[k + "_" + record].values())
                                 for k in ("host", "non_operative", "nonhost")), data["rows"][record])
            self.assertEqual(injected["counts_all"][record + " non_operative differs"], 1)

    def test_direct_release(self):
        release = ROOT / "results/astra"
        report = json.loads((release / "extract-direct/diff-summary.json").read_bytes())
        control = json.loads((release / "extract-direct/control.json").read_bytes())
        astra = json.loads((release / "extract-v1/extract-summary.json").read_bytes())
        self.assertEqual(report["astra"], astra["header"])
        self.assertEqual(control["source"], report["astra"])
        self.assertEqual(control["cause"]["true-disagreement"], 27)
        self.assertEqual(report["claude"]["parser"], "claude")
        self.assertEqual(report["inputs"]["claude"], report["inputs"]["astra"])
        self.assertEqual(report["both_matched_keys"], report["inputs"]["astra"])
        self.assertEqual(report["agreement"], dict(jointly_accepted=8890, core=8890, representation=8825,
                                                   host_path_or_site_differ=65, other_only=0))
        self.assertEqual(report["cause"], {"scope-choice": 3172, "true-disagreement": 0, "adapter-gap": 0})
        self.assertEqual(report["non-operative"], {"conv.end": {"provision": 2696, "ref": 394},
                         "signature-block": {"provision": 27, "ref": 52}, "skeleton=yes": {"provision": 3}})
        self.assertEqual(report["fields_changed"], {"provision host differs": {"host": 2726},
                                                     "ref host differs": {"host": 446}})
        for label, count in report["counts_all"].items():
            self.assertEqual(count, report["cause_by_class"].get(label, {}).get("scope-choice", 0))

    def test_delta_table_covers_every_nonzero_class(self):
        root = ROOT / "results/astra"
        runs = [json.loads((root / name / "diff-summary.json").read_bytes())
                for name in ("extract-diff", "extract-adapter", "extract-direct")]
        original, updated, direct = runs
        self.assertEqual(original["claude"], updated["claude"])
        self.assertEqual(updated["astra"], direct["astra"])
        self.assertEqual(updated["counts_all"]["ref site differs"], 475001)
        self.assertEqual(updated["cause"]["true-disagreement"], 0)
        table = (ROOT / "docs/astra/ASTRA9.md").read_text()
        for label in original["counts_all"]:
            counts = [run["counts_all"][label] for run in runs]
            if any(counts):
                delta = f"{counts[2] - counts[0]:,}".replace("-", "−")
                cells = " | ".join(f"{n:,}" for n in counts)
                self.assertIn(f"| {label} | {cells} | {delta} |", table)
