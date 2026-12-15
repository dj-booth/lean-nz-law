"""Inactive target resolution and context checks."""
import json
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.links import Target, walk
from verify.repealed import classify, inactive


class InactiveTests(unittest.TestCase):
    def test_host_over_embedded_and_local_only(self):
        local = Target("A", "prov", "expired", False)
        other = Target("B", "part", "revoked", False)
        copy = Target("C", "prov", "spent", True)
        index = SimpleNamespace(ids={"x": [local, copy]})
        ext, internal = [ET.Element(k, href="x") for k in ("extref", "intref")]
        self.assertEqual(inactive(index, "B", ext, []), ("provision", "expired", "A", "prov"))
        self.assertIsNone(inactive(index, "B", internal, []))
        index.ids["x"].append(other)
        self.assertIsNone(inactive(index, "C", ext, []))
        self.assertEqual(inactive(index, "B", internal, [])[1], "revoked")

    def test_whole_work_only_for_missing_external_id(self):
        index = SimpleNamespace(ids={}, files={}, cited=lambda s: ("old", "title"), outside=lambda w: "repealed")
        self.assertEqual(inactive(index, "A", ET.Element("extref", href="x"), [])[0], "outside")
        self.assertIsNone(inactive(index, "A", ET.Element("intref", href="x"), []))
        index.files["old"] = "loaded"
        self.assertIsNone(inactive(index, "A", ET.Element("extref", href="x"), []))

    def test_inherited_status_and_deleted_citing_site(self):
        root = ET.fromstring('<act><part deletion-status="spent"><prov id="p"><intref/>'
                             '</prov></part><insertwords><extref/></insertwords></act>')
        sites = [(n.tag, d, b) for n, _, _, _, d, b in walk(root, {"prov", "intref", "extref"})]
        self.assertEqual(sites, [("prov", "spent", ""), ("intref", "spent", ""), ("extref", "", "")])

    def test_outermost_inactive_status_wins_in_both_orders(self):
        for outer, inner in [("spent", "repealed"), ("repealed", "spent")]:
            with self.subTest(outer=outer):
                root = ET.fromstring(f'<part deletion-status="{outer}">'
                                     f'<prov id="p" deletion-status="{inner}"/></part>')
                target, = [Target("work", n.tag, status, embedded)
                           for n, _, _, embedded, status, _ in walk(root, ids=True)]
                index = SimpleNamespace(ids={"p": [target]})
                result = inactive(index, "work", ET.Element("intref", href="p"), [])
                self.assertEqual(result, ("provision", outer, "work", "prov"))

    def test_section_part_and_flat_cues(self):
        def case(inner):
            root = ET.fromstring("<body>" + inner + "</body>")
            return next(classify(s) for n, s, *_ in walk(root, {"extref"}))
        self.assertEqual(case("<part><heading>Miscellaneous and savings</heading>"
                              "<prov><extref/></prov></part>")[:2], ("undetermined", "transitional/savings"))
        self.assertEqual(case("<prov><heading>Application of enactments</heading><extref/></prov>")[1], "application")
        for phrase in ("Application for registration", "Application of proceeds of sale", "Civil application"):
            self.assertEqual(case(f"<prov><heading>{phrase}</heading><extref/></prov>")[1], "undetermined")
        self.assertEqual(case("<crosshead>Transitional provisions</crosshead><prov><extref/></prov>")[1],
                         "transitional/savings")
        self.assertEqual(case("<crosshead>Transitional</crosshead><crosshead>Costs</crosshead>"
                              "<prov><extref/></prov>")[1], "undetermined")

    def test_corpus_and_legacy_denominators(self):
        root = ROOT / "results/astra"
        d = json.loads((root / "repealed.json").read_bytes())
        self.assertEqual(d["host"], {"extref": 162444, "intref": 207710})
        rows = [r for p in d["outside_pages"] for r in json.loads((root / p).read_bytes())["rows"]]
        self.assertEqual(Counter(r["status"] for r in rows), {"repealed": 1717, "revoked": 233})
        self.assertEqual(d["original"], {"transitional/savings": 540, "undetermined": 1166})
        self.assertEqual(sum(d["expanded"].values()), 1706)
        self.assertLess(d["expanded"]["undetermined"], 1166)
        expected = {"intref": [1501, 207, 69, 2], "extref": [5156, 1189, 31, 3]}
        sites = Counter((r[1], r[5]) for p in d["provision_pages"]
                        for r in json.loads((root / p).read_bytes())["rows"])
        for k, counts in expected.items():
            self.assertEqual([sites[k, status] for status in ("repealed", "revoked", "expired", "spent")], counts)
