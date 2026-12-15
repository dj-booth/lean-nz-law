"""Keep the hand checks tied to the XML start tags and the classified differences."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.extract_review import TABLE, anchors, trace


class SourceReviewTests(unittest.TestCase):
    def test_source_locators(self):
        review = json.loads((ROOT / "results/astra/extract-diff/review.json").read_bytes())
        cases = anchors(TABLE)
        self.assertEqual(len(review["hand_checks"]), 29)
        self.assertEqual(sum(map(len, cases.values())), 29)
        self.assertEqual(Counter(c["cohort"] for c in review["hand_checks"]), dict(N=21, P=7, R=1))
        for case in review["hand_checks"]:
            self.assertEqual(cases[case["file"]][case["category"], case["ordinal"]],
                             (case["number"], case["cohort"], case["byte"]))
        contexts = review["contexts"]
        self.assertEqual(contexts["non-operative"], dict(provision=2726, ref=447))
        self.assertEqual(contexts["cause"], {"adapter-gap": 217154, "scope-choice": 4711})
        self.assertEqual(contexts["ref host differs"],
                         {"conv.end": 394, "signature-block": 52, "struckoutwords": 1})
        self.assertEqual(contexts["site_areas"], dict(explnote=21829, promulgation=5729))
        self.assertEqual(contexts["note identifiers differ"]["(P)"], 73)

    def test_offset_is_measured_in_original_bytes(self):
        raw = '<act>ā<signature-block><intref id="i"/></signature-block></act>'.encode()
        offset = raw.index(b"<intref")
        row = {"class": "ref host differs", "type": "ref", "fields": ["host"], "cause": "scope-choice",
               "both_accepted": True, "cohort": "newly-admitted",
               "claude": dict(host=True), "astra": dict(ordinal=1, ref_id="i", kind="intref", host=False)}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "source"
            path.write_bytes(raw)
            stats, checked = defaultdict(Counter), []
            trace(path, [row], {("ref host differs", 1): (1, "N", offset)}, stats, checked)
            self.assertEqual(checked[0]["ancestors"], ["act", "signature-block"])
            self.assertEqual(stats["ref host differs"], {"signature-block": 1})
            with self.assertRaisesRegex(ValueError, "offset"):
                trace(path, [row], {("ref host differs", 1): (1, "N", offset - 1)}, stats, checked)
            path.write_bytes(raw.replace(b"signature-block", b"body"))
            with self.assertRaisesRegex(ValueError, "outside reviewed"):
                trace(path, [row], {}, stats, checked)
