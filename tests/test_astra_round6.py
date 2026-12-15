"""Regression checks for the AUDIT-6 archive comparisons."""
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.round6 import INDEX_SHA, NOTICE, PINS, RESULTS, REVS, read, revision, transition


def report(key):
    return read(RESULTS / f"review-claude-{key}.json")


class AuditSixTests(unittest.TestCase):
    def test_archives_and_pilot(self):
        for key in REVS:
            data = report(key)
            rev = revision(key)
            self.assertEqual((data["revision"], data["tree"]), (rev, PINS[rev]))
            self.assertEqual(data["tools_tree"], report(data["pipeline"])["tools_tree"])
            self.assertEqual(data["index_sha256"], INDEX_SHA)
            self.assertEqual(data["history_links"], 43324)
            self.assertEqual(data["generated"], report("35e8ac5")["generated"])
            self.assertEqual(data["chains"]["links"], 30371)
            self.assertEqual(data["chains"]["findings"], 7)
            self.assertEqual(data["chains"]["named_by"],
                             {"identifier": 30176, "amending-leg title": 8, "nothing": 187})
            doc = (ROOT / f"docs/astra/REVIEW-CLAUDE-{key}.md").read_text()
            for value in (NOTICE, rev, PINS[rev], f'review-claude-{key}.json', f'{data["tests"]} archived'):
                self.assertIn(value, doc)

    def test_title_disambiguation_and_manifest_population(self):
        data = report("35e8ac5")
        self.assertEqual(data["probes"]["unique"]["amending-leg title"], 1)
        for key in ("two_titles", "shared_title"):
            self.assertEqual(data["probes"][key]["nothing"], 1)
        evidence = data["title_evidence"]
        self.assertEqual(evidence["links"], 176390)
        for name, matched, absent in [("manifest", 49, 4), ("loaded", 52, 0)]:
            series = evidence[name]
            self.assertEqual(series["outcomes"], {"match": matched, "nowhere": absent, "mismatch": 0})
            self.assertEqual(series["named"], matched+absent)
            self.assertEqual(Counter(r[-1] for r in series["rows"]), +Counter(series["outcomes"]))

    def test_moved_member_is_not_a_split(self):
        row = dict(kind="live", cause="form", path="1")
        old = {("work", (1, 2, 3, 4)): row}
        split = {("work", (1, 2)): row, ("work", (3, 4)): row}
        self.assertEqual(transition(old, split)["mapping"][0]["outcome"], "split")
        with self.assertRaisesRegex(ValueError, "Partial overlap"):
            transition(old, {("work", (1, 2)): row})
        with self.assertRaisesRegex(ValueError, "Unexplained"):
            transition(old, {("other", (1, 2)): row})

    def test_live_groups_and_net_gap(self):
        data = report("15e0550")["duplicates"]
        self.assertEqual(data["causes"], {"note-mark": 148, "form": 74, "explnote": 44,
                                         "schedule": 95, "body": 44, "other": 7})
        self.assertEqual(sum(data["prior"].values()), 1134)
        self.assertEqual(sum(data["head"].values()), 1091)
        self.assertEqual(data["head"]["live"], 185)
        live = [r for r in data["mapping"] if r["before"] == "live"]
        self.assertEqual(len(live), 412)
        self.assertEqual(Counter(r["outcome"] for r in live),
                         {"no counterpart": 45, "split": 2, "live": 185, "alternatives": 2,
                          "note-mark": 144, "unlabelled": 34})
        self.assertEqual(data["net_gap"], 42)
        lost = [r for r in live if r["outcome"] == "no counterpart"]
        self.assertEqual(len({r["work"] for r in lost}), 18)
        self.assertEqual(sum(len(r["positions"]) for r in lost), 93)
        for row in live:
            self.assertEqual(row["positions"], sorted(set(row["positions"])))
            self.assertGreater(row["positions"][0], 0)
            if row["outcome"] == "no counterpart":
                self.assertEqual(row["after"], [])
            else:
                self.assertEqual(sorted(p for _, group in row["after"] for p in group), row["positions"])
        self.assertEqual([r["before"] for r in data["mapping"] if r["before"] != "live"], ["all-repealed"])

    def test_flattening_and_positive_controls(self):
        control = report("42db77e")["scope_removal"]
        for key in ("claude_failed", "astra_failed"):
            self.assertEqual(control[key], ["M35", "M37", "M39", "M41", "M43", "M45"])
        self.assertEqual(control["unaffected"], 10)
        probes = report("3a6ed75")["mutations"]
        self.assertEqual([r["id"] for r in probes], [f"M{i}" for i in range(1, 51)])
        self.assertEqual(sum(r["injected"] for r in probes), 72)
        self.assertTrue(all(r["injected"] == r["caught"] and not r["missed"] for r in probes))
