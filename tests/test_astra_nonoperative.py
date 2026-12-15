"""Incoming links, direct histories and the decision table."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.extract import document
from verify.extract_io import encode
from verify.nonoperative import inventory, table


class NonOperativeTests(unittest.TestCase):
    def test_forward_incoming_reference_and_local_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp)
            (corpus / "xml").mkdir()
            source = corpus / "data.jsonl"
            examples = {"a.xml": b'<act><extref href="p"/><intref href="p"/><extref href="s"/></act>',
                        "b.xml": b'''<act><conv.end><schedule id="s"><signature-block>
                            <prov id="p"><label>1</label><history-note id="n"/>
                            <quote><prov id="q"/></quote></prov><intref href="p"/>
                            </signature-block></schedule></conv.end><intref href="p"/>
                            <prov id="h"><history-note id="m"/></prov></act>'''}
            with source.open("wb") as stream:
                stream.write(encode(dict(type="header", format="nzlaw-extract", version=2, parser="astra",
                                         parser_revision="test", corpus_files=2)))
                for name, raw in examples.items():
                    (corpus / "xml" / name).write_bytes(raw)
                    data = document(raw, name, name[:-4], defaultdict(Counter))
                    for key in sorted(data):
                        for row in data[key]:
                            stream.write(encode(row))
            row, = inventory(source, corpus)
            self.assertEqual(row["hits"], {"intref": 1, "extref": 1})
            self.assertEqual(row["other_targets"], {"extref": 1})
            self.assertEqual(row["blocks"], {"conv.end": 1})
            self.assertEqual((row["all"], row["notes"]), (3, 1))

    def test_released_table(self):
        path = ROOT / "results/astra/brief10/nonoperative.json"
        rows = json.loads(path.read_bytes())["rows"]
        self.assertEqual(len({r["file"] for r in rows}), 50)
        self.assertEqual([r["non_operative"] for r in rows[:5]], [1010, 347, 271, 270, 136])
        self.assertEqual(sum(r["notes"] for r in rows), 96)
        self.assertEqual(rows[1]["notes"], 74)
        self.assertEqual(sum(r["non_operative"] for r in rows), 2726)
        self.assertEqual(sum(r["all"] for r in rows), 70702)
        self.assertEqual(sum((Counter(r["hits"]) for r in rows), Counter()),
                         {"extref": 49, "intref": 9, "atidlm:link": 15})
        self.assertEqual(sum((Counter(r["other_targets"]) for r in rows), Counter()),
                         {"extref": 7, "intref": 28, "atidlm:link": 22, "pageref": 3})
        self.assertEqual(table(rows), (ROOT / "docs/astra/NON-OPERATIVE.md").read_text())
