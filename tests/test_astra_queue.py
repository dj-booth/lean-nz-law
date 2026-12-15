"""Pinned post-audit archive review controls."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.queue import NOTICE, PINS, REVS, by_site, read, result_path, revision
from verify.scale import corpus_reports


def report(key):
    return read(result_path(key))


class QueueTests(unittest.TestCase):
    def test_trees_and_reviews(self):
        previous = None
        scale = corpus_reports(ROOT / "results/astra")
        for key in REVS:
            data = report(key)
            self.assertEqual(data["previous"], previous)
            previous = revision(key)
            self.assertEqual((data["revision"], data["tree"]), (previous, PINS[previous]))
            self.assertEqual(data["tools_tree"], report(data["pipeline"])["tools_tree"])
            self.assertNotIn(result_path(key).name, scale)
            self.assertLess(result_path(key).stat().st_size, 1000000)
            doc = (ROOT / f"docs/astra/REVIEW-CLAUDE-{key}.md").read_text()
            for value in (NOTICE, data["tree"], previous, result_path(key).name):
                self.assertIn(value, doc)
            self.assertGreaterEqual(data["tests"], 63)

    def test_coverage_and_membership_stable(self):
        base = report("1edf99b")
        self.assertEqual(base["claims"]["theorems"], 386)
        for i, key in enumerate(REVS):
            data = report(key)
            for field in ("indexed_membership_sha256", "claims", "normalized", "counts"):
                self.assertEqual(data[field], base[field])
            self.assertEqual(data["generated"] == base["generated"], i < 3)

    def test_probe_deltas(self):
        for i, key in enumerate(REVS):
            data = report(key)
            expected = ["M13", "M20", "M21", "M33"] if i < 5 else ["M13"]
            probes = report(data["probe_revision"])["probes"]
            self.assertEqual([r["id"] for r in probes if r["missed"]], expected)
            self.assertEqual(data["missed"], expected)
            self.assertEqual(data["main_caught"], 34-len(expected))
            self.assertEqual(data["numbering_caught"], 16)

    def test_marker_and_true_duplicate_controls(self):
        data = report("4e3f1b3")["numbering"]
        self.assertEqual(data, report("79fb26a")["numbering"])
        self.assertEqual(data["previous_live"], {"live": 228, "alternatives": 2, "unlabelled": 34, "note-mark": 148})
        self.assertEqual(data["among_strict"]["live"], 31)
        self.assertEqual(data["hand_checked"]["true duplicate"], {"live": 6})
        starred = [r[-1] for r in data["examples"] if r[0].endswith(("_1989_295", "_1999_238"))]
        self.assertEqual(starred, ["note-mark", "note-mark"])

    def test_insertions_and_unparsed_sites(self):
        insert = report("9e566ed")["insertions"]
        self.assertEqual(insert["claude_host_refs_inside_insertwords"],
                         {"intref": 1679, "extref": 553, "leg-title": 392})
        self.assertEqual(report("280cdca")["shared"]["tables"], ["DLM5977537"])
        copies = report("9f4b9ff")["unparsed"]
        self.assertEqual(copies["statuses"], dict(live=67, repealed=6, revoked=1))
        self.assertEqual(len(copies["inactive"]), 7)
        self.assertEqual(len({row[3] for row in copies["inactive"]}), 5)

    def test_site_subtotals(self):
        counts = report("6ad420b")["counts"]
        for scope, expected in [("all", (292, 7471)), ("live", (276, 7427))]:
            self.assertEqual((counts[scope]["references_with_findings"], counts[scope]["external_unverified_refs"]),
                             expected)
        small = {"summary": {"dangling_refs": 0}}
        from verify.queue import LISTS
        small.update({k: [] for k in LISTS})
        small["dangling_refs"] = [dict(site_status="expired", instrument_id="one", ref_index=0)]
        with self.assertRaisesRegex(ValueError, "Site counts"):
            by_site(small)
