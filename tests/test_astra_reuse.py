"""Regression tests for starred choices and reused numbering."""
import json
import sys
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.labels import internal_hint


class ReuseTests(unittest.TestCase):
    def test_starred_form_markers(self):
        rows = json.loads((ROOT / "results/astra/review-claude-fcf050a.json").read_bytes())["duplicates"]["live"]
        markers = [r for r in rows if r["path"] == "*1" and "assessment" in r]
        self.assertEqual({r["positions"][0] for r in markers}, {3429, 1789})
        self.assertEqual({r["assessment"] for r in markers}, {"tool error"})

    def test_unique_child_does_not_identify_reused_parent(self):
        root = ET.fromstring("""<act><schedule deletion-status="repealed" id="old"><label>12</label></schedule>
            <schedule id="new"><label>12</label><part id="p"><label>3</label></part></schedule>
            <intref>Part 3 of Schedule 12</intref></act>""")
        hint = internal_hint(root, root[-1], [root])
        self.assertEqual(hint["status"], "ambiguous")
        self.assertEqual([m["id"] for m in hint["matches"]], ["p"])
        self.assertEqual([m["deleted"] for m in hint["label_reuse"][0]["candidates"]], [True, False])
        root[0][0].text = "13"
        self.assertEqual(internal_hint(root, root[-1], [root])["status"], "label_match")

    def test_summary_proceedings(self):
        rows = json.loads((ROOT / "results/astra/absent-001.json").read_bytes())["rows"]
        matches = [r for r in rows if r["scope"] == "host" and r["kind"] == "extref"
                   and r["label_hint"].get("label_reuse")]
        self.assertEqual([r["ordinal"] for r in matches], [7, 14])
        for r in matches:
            self.assertEqual(r["label_hint"]["status"], "ambiguous")
            self.assertEqual({c["id"] for c in r["label_hint"]["label_reuse"][0]["candidates"]},
                             {"LMS135258", "LMS136062"})
