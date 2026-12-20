import json
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.parity import alignment, label, untagged_runs
from verify.parallels import analyse, treaty_headings


class AlignmentTests(unittest.TestCase):
    def test_order_and_hierarchy(self):
        a, b = [ET.fromstring(f'<prov><label>{n}</label></prov>') for n in ("1", "2")]
        self.assertEqual(alignment([a, b], [b, a])["order"], "reordered")
        self.assertEqual(alignment([a, b], [a, b])["order"], "same")
        self.assertFalse(alignment([a, b], [a])["same_counts"])
        parent = ET.fromstring('<prov><label>1</label><prov><label>2</label></prov></prov>')
        self.assertEqual(alignment([a, b], [parent])["order"], "different labels")

    def test_untagged_headings_need_both_languages(self):
        head = '<head1><heading>The Text in English</heading></head1>'
        def pairs(s):
            root = ET.fromstring('<schedule><conv><conv.body>' + s + '</conv.body></conv></schedule>')
            return list(untagged_runs(root))
        self.assertFalse(pairs(head + head))
        self.assertFalse(pairs(head))
        self.assertEqual(len(pairs(head + head.replace("English", "Māori"))), 1)

    def test_treaty_title_evidence(self):
        expected = json.loads((ROOT / "fixtures/astra/treaty-headings.json").read_bytes())
        report = json.loads((ROOT / "results/astra/parity.json").read_bytes())
        self.assertEqual(report["treaty"], expected)
        body = ET.Element("conv.body")
        for h in expected["headings"]:
            head = ET.SubElement(body, "head1", id=h["id"])
            ET.SubElement(head, "heading").text = h["title"]
        root = ET.fromstring("<schedule><label>1</label></schedule>")
        root.append(body)
        self.assertEqual(treaty_headings(root), expected)
        body[1][0].text = "Other text"
        with self.assertRaises(ValueError):
            treaty_headings(root)

    def test_capture_preserves_tagged_results(self):
        root = ET.fromstring('<act><body><prov xml:lang="mi-NZ"><label>1</label></prov>'
                             '<prov><label>1</label></prov></body></act>')
        observed = []
        self.assertEqual(analyse(root), analyse(root, lambda a, b: observed.append(alignment(a, b))))
        self.assertEqual(observed[0]["order"], "same")

    def test_complete_alignment(self):
        d = json.loads((ROOT / "results/astra/alignment.json").read_bytes())
        self.assertEqual((d["files"], d["instruments"], d["explicit"], len(d["tagged"])), (8890, 38, 3425, 115))
        self.assertEqual(len(d["claude_groups"]), 213)
        self.assertEqual(len([r for r in d["candidates"] if "positions" in r]), 8)
        self.assertEqual(set(d["undetermined"]), {"act_public_2001_10", "act_public_2017_7"})
        treaty, = [r for r in d["candidates"] if r["work"] == "act_public_1975_114" and r.get("schedule") == "1"]
        self.assertEqual(treaty["opening_paragraphs"], [3, 1])
        self.assertEqual(treaty["order"], "same")
        self.assertEqual([row[2] for row in treaty["mi"]["labels"]], ["1", "2", "3"])

    def test_bare_schedule_and_part_prefixes(self):
        mi = ET.fromstring("<schedule><label>Āpitihanga 1</label><part><label>Wāhanga 1</label></part></schedule>")
        en = ET.fromstring("<schedule><label>1</label><part><label>1</label></part></schedule>")
        self.assertEqual(alignment([mi], [en])["order"], "same")
        mi.find("label").text = "Āpitihanga 2"
        self.assertEqual(alignment([mi], [en])["order"], "different labels")
        self.assertEqual(label(ET.fromstring("<prov><label>Āpitihanga 1</label></prov>")), "Āpitihanga 1")

    def check_first_schedule(self, work, ids):
        rows = json.loads((ROOT / "results/astra/alignment.json").read_bytes())["tagged"]
        pair, = [r for r in rows if r["work"] == work and r["starts"] == ids]
        self.assertEqual(pair["mi"]["labels"][0], [0, "schedule", "1"])
        self.assertEqual(pair["order"], "same")
        self.assertTrue(pair["same_counts"])

    def test_act_2022_14_schedule_1(self):
        self.check_first_schedule("act_public_2022_14", ["LMS557851", "LMS557893"])

    def test_sr_2023_210_schedule_1(self):
        self.check_first_schedule("secondary-legislation_pco-drafted_2023_210", ["LMS883612", "LMS883616"])

    def test_hand_checks_cover_all_unequal_members(self):
        groups = json.loads((ROOT / "results/astra/alignment.json").read_bytes())["claude_groups"]
        manual = (ROOT / "docs/astra/ALIGNMENT-CHECKS.md").read_text()
        differences = [g for g in groups if not g["same_counts"] or not g["same_order"]]
        self.assertEqual(len(differences), 12)
        self.assertEqual(sum(g["same_order"] for g in differences), 3)
        for g in differences:
            a, b = g["members"]
            positions = " / ".join(str(m["id"] or m["position"]) for m in [a, b])
            counts = " / ".join(str(a["counts"].get(k, 0)) for k in ("subprov", "label-para", "para"))
            kind = "Count only" if g["same_order"] else "Count and order"
            self.assertIn(f"| {positions} | {counts} | {kind} |", manual)
