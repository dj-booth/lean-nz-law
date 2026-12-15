"""Integrity of pinned archive review records."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.archives import PINS
from verify.round5 import NOTICE, REVS, RESULTS, read, revision


class PinnedReview(unittest.TestCase):
    def test_commit_tree_test_and_document(self):
        for key in REVS:
            data = read(RESULTS / f"review-claude-{key}.json")
            doc = (ROOT / f"docs/astra/REVIEW-CLAUDE-{key}.md").read_text()
            self.assertEqual((data["notice"], data["revision"], data["tree"]),
                             (NOTICE, revision(key), PINS[revision(key)]))
            self.assertGreaterEqual(data["tests"], 57)
            for value in (data["tree"], data["revision"], NOTICE):
                self.assertIn(value, doc)

    def test_or_rule_changes_only_after_fix(self):
        for key in REVS:
            data = read(RESULTS / f"review-claude-{key}.json")
            self.assertEqual(data["clause17"], "alternatives" if key in REVS[-2:] else "live")
            self.assertEqual(data["summary"]["defined_term_faults"], 63)
            self.assertEqual(data["amendment_links"], 30371)
            if key != REVS[0]:
                self.assertTrue(data["same_generated"])

    def test_rejoined_samples(self):
        d = read(RESULTS / "review-claude-1edf99b.json")["cross_review"]
        self.assertTrue(d["astra"].startswith("9a9b678"))
        self.assertEqual(d["matched"], dict(absent_extrefs=20, parity=10, duplicate_groups=10))
