"""The independent reader and its release format, including negative controls."""
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.extract import build, document
from verify.extract_io import Shards, digest, read_rows


def read(source):
    return document(source.encode(), "x.xml", "x", defaultdict(Counter))


class ExtractTests(unittest.TestCase):
    def test_structure_and_language(self):
        groups = read('''<act id="a" xml:lang="en-NZ"><novel id="same" xml:lang="mi-NZ">
        <prov deletion-status="revoked" id="p"><label> 2A </label><subprov><label/>
        <label-para deletion-status="expired"><label>ā</label><intref/></label-para>
        </subprov></prov></novel><prov id="same"><label/></prov></act>''')
        self.assertTrue(groups["file"][0]["accepted"])
        self.assertEqual([r["id"] for r in groups["id"]], ["a", "same", "p", "same"])
        self.assertEqual([r["class"] for r in groups["id"]], ["target", "non-target", "target", "target"])
        self.assertEqual([r["kind"] for r in groups["lang"]], ["novel"])
        self.assertEqual([r["path"] for r in groups["provision"]], [["2A"], ["2A", "ā"], []])
        p, child, last = groups["provision"]
        self.assertEqual((p["lang"], child["status"], child["deletion-status"], last["lang"]),
                         ("mi-NZ", "repealed", "expired", "en-NZ"))
        self.assertIsNone(groups["ref"][0]["href"])
        self.assertEqual(groups["ref"][0]["site_status"], "repealed")

    def test_metadata_and_nonhost(self):
        groups = read('''<regulation xmlns:x="http://www.arbortext.com/namespace/atidlm">
        <front><pursuant><intref href="A"/></pursuant></front>
        <promulgation><extref href="B"/></promulgation>
        <explnote><x:link><x:linkcontent>hidden</x:linkcontent>
        <x:resourcepair x:targetXmlId="C"/></x:link></explnote>
        <resourcepair x:targetXmlId="D"/><quote.in id="q" href="E"><term/></quote.in>
        </regulation>''')
        self.assertEqual([(r["kind"], r["href"], r["host"]) for r in groups["ref"]],
                         [("intref", "A", True), ("extref", "B", False),
                          ("atidlm:link", "C", False), ("resourcepair", "D", True),
                          ("term", None, False)])
        self.assertNotIn("hidden", str(groups))
        self.assertEqual(groups["id"][0]["id"], "q")

    def test_history_occurrences(self):
        notes = read('''<act><prov id="p"><history-note id="n">unpublished
        <amending-leg>First</amending-leg> (2002 No 3 (P))
        <amending-leg>Second</amending-leg> (SR 1980/001) (SL 2021/9) (2000 No 8 (L))
        <amendment-date> 1 June 2000 </amendment-date></history-note>
        </prov><history-note/></act>''')["note"]
        self.assertNotIn("unpublished", str(notes))
        self.assertEqual(notes[0]["identifiers"], ["Act 2002 No 3 (P)", "SR 1980/1",
                                                    "SL 2021/9", "Act 2000 No 8 (L)"])
        self.assertEqual(notes[0]["titles"], ["First", "Second"])
        self.assertEqual(notes[0]["dates"], ["1 June 2000"])
        self.assertEqual([n["provision_id"] for n in notes], ["p", None])

    def test_non_operative_context_inherits_and_counts_once(self):
        stats = defaultdict(Counter)
        data = document(b'''<act><conv.end><signature-block><prov/><intref/></signature-block></conv.end>
            <signature-block><extref/></signature-block><prov skeleton="yes"><term/></prov>
            <struckoutwords><intref/></struckoutwords><insertwords><intref/></insertwords></act>''',
                        "x.xml", "x", stats)
        self.assertEqual([p["host"] for p in data["provision"]], [False, False])
        self.assertEqual([r["host"] for r in data["ref"]], [False] * 4 + [True])
        self.assertEqual(stats["non-operative"], {"conv.end.provision": 1, "conv.end.ref": 1,
                         "signature-block.ref": 1, "skeleton=yes.provision": 1,
                         "skeleton=yes.ref": 1, "struckoutwords.ref": 1})

    def test_manifest_check_and_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp)
            out = corpus / "out"
            (corpus / "xml").mkdir()
            with (corpus / "manifest.jsonl").open("w") as stream:
                for name, data in [("b", b"<broken>"), ("a", b'<act id="X"/>')]:
                    path = corpus / "xml" / (name + ".xml")
                    path.write_bytes(data)
                    print(json.dumps(dict(xml_path=path.name, version_id=name, work_id=name,
                                          sha256=digest(data))), file=stream)
            summary = build(corpus, out)
            self.assertEqual(summary["accepted"], 1)
            self.assertEqual(summary, build(corpus, out, check=True))
            rows = list(read_rows(out))
            self.assertEqual([r["type"] for r in rows], ["header", "file", "id", "file"])
            self.assertFalse(rows[-1]["accepted"])
            page = next(out.glob("*.gz"))
            page.write_bytes(page.read_bytes() + b"!")
            with self.assertRaisesRegex(ValueError, "checksum"):
                build(corpus, out, check=True)
            path.write_bytes(b"<changed/>")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                build(corpus, out, check=True)

    def test_split_even_within_one_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            writer = Shards(out)
            row = dict(type="id", file="a.xml", id="ā" * 300000)
            writer.add(row)
            writer.add(row)
            writer.finish({})
            self.assertEqual(len(writer.pages), 2)
            self.assertEqual(list(read_rows(out)), [row, row])
            self.assertEqual(writer.pages[0]["sha256"], writer.pages[1]["sha256"])
            next(out.glob("*.gz")).unlink()
            check = Shards(out, check=True)
            check.add(row)
            check.add(row)
            with self.assertRaisesRegex(ValueError, "Unexpected shards"):
                check.finish({})

    def test_manifest_only_check_and_stream(self):
        with tempfile.TemporaryDirectory() as tmp, patch("verify.extract_io.RELEASE", Path(tmp).resolve()):
            out = Path(tmp) / "diff"
            rows = [dict(type="ref", file=name) for name in ("a_1", "b_2")]
            writer = Shards(out, "diff")
            for row in rows:
                writer.add(row)
            writer.finish({})
            saved = {p.name: p.read_bytes() for p in out.iterdir()}
            self.assertEqual(set(saved), {"diff-manifest.json", "diff-summary.json"})
            stream = io.BytesIO()
            check = Shards(out, "diff", True, stream)
            for row in rows:
                check.add(row)
            check.finish({})
            self.assertEqual(saved, {p.name: p.read_bytes() for p in out.iterdir()})
            manifest = out / "diff-manifest.json"
            data = stream.getvalue()
            self.assertEqual(list(read_rows(manifest, io.BytesIO(data))), rows)
            for bad in (data[:-1], data + b"\n", data.replace(b"b_2", b"b_3"), b""):
                with self.assertRaisesRegex(ValueError, "JSONL|row count"):
                    list(read_rows(manifest, io.BytesIO(bad)))
            changed = Shards(out, "diff", True)
            changed.add(dict(rows[0], file="a_3"))
            with self.assertRaisesRegex(ValueError, "JSONL"):
                changed.finish({})

    def test_corpus_release(self):
        directory = ROOT / "results/astra/extract"
        data = json.loads((directory / "extract-summary.json").read_bytes())
        manifest = json.loads((directory / "extract-manifest.json").read_bytes())
        self.assertEqual((data["accepted"], data["refused"], data["distinct_ids"]), (8890, [], 1471522))
        self.assertEqual(data["rows"], dict(header=1, file=8890, id=1471668, lang=3425,
                                            note=186767, provision=1505119, ref=822472))
        self.assertEqual(data["id_kinds"]["history-note"], 186766)
        for name, total, with_id in [("prov", 253532, 253485), ("intref", 214244, 202344),
                                     ("extref", 294893, 229980), ("amending-provision", 176618, 171165)]:
            self.assertEqual((data["elements"][name], data["id_kinds"][name]), (total, with_id))
        self.assertEqual(data["elements"]["atidlm:link"], 51609)
        self.assertEqual(data["other_href"], {"quote.in": 1})
        self.assertEqual(data["files"]["mi_provision"], 36)
        self.assertEqual(data["non-operative"], {
            "conv.end.provision": 3056, "conv.end.ref": 567, "signature-block.provision": 27,
            "signature-block.ref": 75, "skeleton=yes.provision": 142, "skeleton=yes.ref": 15,
            "struckoutwords.ref": 1})
        self.assertEqual((data["host_languages"]["mi-NZ"], data["nonhost_languages"]["mi-NZ"]),
                         (2960, 16))
        self.assertEqual(sum(data["rows"].values()), manifest["rows"])
        self.assertEqual(sum(p["rows"] for p in manifest["shards"]), manifest["rows"])
        self.assertTrue(all(p["bytes"] < 1_000_000 for p in manifest["shards"]))
        self.assertEqual(data["header"]["parser_revision"],
                         "sha256:" + digest((ROOT / "tools/verify/extract.py").read_bytes()))
