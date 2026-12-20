"""Scope, control, and source-join checks for the two numbering revisions."""
import json
import os
import sys
import unittest
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.archives import PINS
from verify.corpus import NOTICE
from verify.links import walk
from verify.pilot_review import SITE_METRICS, host, root_groups
from verify.review_duplicates import classify, join, raw_members
from verify.review_tables import render
from verify.round4 import REVISIONS, TIP


PILOT = Path(os.getenv("NZW_PILOT_DIR", ROOT.parent / (ROOT.name + "-context") / "pilot")) / "xml"


class NumberingTests(unittest.TestCase):
    @unittest.skipUnless(len(list(PILOT.glob("*.xml"))) == 25, "Set NZW_PILOT_DIR for the local pilot")
    def test_inserted_host_references_overlapping_repeal(self):
        all_sites, deleted = Counter(), Counter()
        for file in sorted(PILOT.glob("*.xml")):
            root = ET.parse(file).getroot()
            for ref, stack, _, _, status, block in walk(root, {"intref", "extref", "leg-title"}):
                if block or not host(stack + [ref]) or not any(n.tag == "insertwords" for n in stack):
                    continue
                all_sites[ref.tag] += 1
                if status in ("repealed", "expired"):
                    deleted[ref.tag] += 1
        self.assertEqual(all_sites, {"intref": 1679, "extref": 553, "leg-title": 392})
        self.assertEqual(deleted, {"extref": 10, "leg-title": 1})

    def test_scope_changes_and_cascade(self):
        def groups(xml):
            root = ET.fromstring("<body>" + xml + "</body>")
            labels = {n: (True, lang, "") for n, _, _, lang, _, _ in raw_members(root)}
            return list(root_groups(root, labels, True))

        item = "<label-para><label>a</label></label-para>"
        section = "<prov><label>1</label>" + item + "</prov>"
        for heading in ("<head3/>", "<head6/>"):
            self.assertEqual(groups((heading + section) * 2), [])
        self.assertEqual(len(groups(section * 2)), 1)
        self.assertEqual(groups(section + section.replace("<prov>", '<prov xml:lang="mi-NZ">')), [])
        self.assertEqual(groups(("<def-para/>" + item) * 2), [])
        self.assertEqual(groups(("<preamble-block>" + item + "</preamble-block>") * 2), [])
        block = f"<para><text>First</text>{item}</para>"
        self.assertEqual(groups(block * 2), [])
        self.assertEqual(len(groups(block + f"<para>{item}</para>")), 1)

    def test_classification_is_exclusive_and_joins_idless_rows(self):
        def sample(label):
            item = f"<label-para><label>{label}</label></label-para>"
            root = ET.fromstring(f"<act><body>{item}</body><end><explnote>{item}</explnote></end></act>")
            row = dict(members=[0, 1], ids=["", ""], statuses=["live", "live"], lang="en-NZ", path=label)
            document = dict(provisions=2, rows=[row])
            return root, document
        for label, category in [("a", "explnote"), ("*1", "note-mark"), ("□", "note-mark")]:
            root, doc = sample(label)
            _, group = next(join(root, doc))
            self.assertEqual(classify(group), category)
            doc["rows"][0]["statuses"][0] = "expired"
            with self.assertRaises(AssertionError):
                list(join(root, doc))


class PublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        name = "review-claude-" + TIP[:7]
        cls.path = ROOT / "results/astra" / (name + ".json")
        cls.data = json.loads(cls.path.read_bytes())
        cls.doc = (ROOT / f"docs/astra/REVIEW-CLAUDE-{TIP[:7]}.md").read_text()

    def test_commit_tree_and_mutation_evidence(self):
        d = self.data
        self.assertEqual(d["notice"], NOTICE)
        self.assertEqual(d["trees"], {rev: PINS[rev] for rev in REVISIONS})
        self.assertEqual(d["changed"], ["docs/PILOT-claude.md"])
        self.assertTrue(d["identical_indexed_report"] and d["identical_mutations"])
        self.assertEqual([r["id"] for r in d["mutations"]], [f"M{i}" for i in range(1, 51)])
        self.assertEqual([r["id"] for r in d["mutations"] if r["missed"]],
                         ["M6", "M12", "M13", "M20", "M21", "M33"])
        self.assertLess(self.path.stat().st_size, 1_000_000)
        self.assertEqual(self.doc.split("<!-- generated tables -->\n\n")[1], render(d))

    def test_breakdown_and_c4_members(self):
        d = self.data["duplicates"]
        self.assertEqual(sum(d["pilot"].values()), 72)
        self.assertEqual(d["pilot"]["live"], 0)
        self.assertEqual(sum(d["corpus"].values()), 1134)
        self.assertEqual(len(d["live"]), d["corpus"]["live"])
        self.assertEqual(len(d["live"]), 412)
        self.assertEqual(Counter(r["cause"] for r in d["live"]), d["causes"])
        self.assertEqual(Counter(r["c4"] for r in d["live"]), d["c4_bridge"])
        checked = [r for r in d["live"] if "assessment" in r]
        self.assertEqual(len(checked), 20)
        self.assertEqual({r["cause"] for r in checked}, set(d["causes"]))
        self.assertTrue(all(len(r["excerpts"]) == 2 for r in checked))
        self.assertEqual({r["path"] for r in checked if r["c4"] == "C4 within language"}, {"1", "5A", "30"})

    def test_pilot_counts_and_live_front_subsets(self):
        old = json.loads((ROOT / "results/astra/review-claude-bb6f038.json").read_bytes())
        self.assertEqual(set(self.data["acts"]), set(old["acts"]))
        for work, a in self.data["acts"].items():
            self.assertEqual(a["claude"], a["reproduced"])
            self.assertEqual(a["astra"]["duplicate_labels"], 0)
            for k in SITE_METRICS:
                self.assertEqual(a["claude"][k], a["astra_all"][k] + a["front"][k])
                self.assertEqual(a["live"][k], a["astra"][k] + a["front_live"][k])
                self.assertEqual(a["claude"][k], old["acts"][work]["claude"][k])
