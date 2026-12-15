import json
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from mutation import run


class MutationTests(unittest.TestCase):
    def test_cli_roundtrip(self):
        source = ROOT / "fixtures/astra/mutation/sites.xml"
        with tempfile.TemporaryDirectory() as tmp:
            rows = run.run(source, Path(tmp))
            self.assertEqual(rows, json.loads((Path(tmp) / "detection.json").read_text()))
            self.assertEqual(len(rows), 14)
            self.assertFalse(list(Path(tmp).rglob("*.xml")))
            self.assertTrue(all(row[2] > 0 for row in rows))
            for i in (1, 3, 4, 5, 11, 14):
                self.assertEqual(rows[i - 1][4], 0, rows[i - 1])

    def test_schema_and_cascades(self):
        self.assertEqual(run.compare(1, {}, None, 1)[-1], "unknown report field")
        self.assertEqual(run.compare(4, {"duplicate_labels": []},
                                     {"counts": {"duplicate_labels": 9}}, 1)[3:5], [1, 0])
        self.assertEqual(run.compare(7, {"non_target_refs": []},
                                     {"non_target_refs": [1, 2]}, 3)[3:5], [2, 1])

    @unittest.skipUnless(list((run.PILOT / "xml").glob("act_public_1961_43_*.xml")),
                         "Crimes Act pilot unavailable. Set NZW_PILOT_DIR to the directory containing xml/")
    def test_crimes_sites_and_inheritance(self):
        root = ET.parse(run.default_xml()).getroot()
        companion, cases = run.prepare(root)
        self.assertEqual(len(cases), 14)
        self.assertTrue(all(edits for edits, count in cases))
        self.assertEqual(cases[10][0][0][0].get("document"), companion.get("id"))
        inherited = cases[13][0][0][2]
        self.assertIsNotNone(root.find(f".//part[@deletion-status='repealed']/prov[@id='{inherited}']"))
        self.assertIsNone(root.find(f".//prov[@id='{inherited}']").get("deletion-status"))

    def test_paired_numbering_probes(self):
        from mutation.review import numbering_cases, instrument
        cases = list(numbering_cases())
        self.assertEqual(len(cases), 16)
        for n in range(0, 16, 2):
            _, mutation, expected = cases[n]
            _, control, duplicate = cases[n+1]
            self.assertNotEqual(mutation, control)
            for case in (mutation, control):
                root = ET.fromstring(instrument(4, case))
                for ident in ("DLM41", "DLM42"):
                    self.assertIsNotNone(root.find(f".//*[@id='{ident}']"))
            self.assertEqual(duplicate, [("live", ["DLM41", "DLM42"])])
            self.assertEqual([k for k, ids in expected], ["parallel-text"] * (2 if n >= 12 else 0))
