"""Check the occurrence table and the source locators without requiring the corpus."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.evidence import defect
from verify.review_tables import table


class EvidenceTests(unittest.TestCase):
    def test_one_row_per_host_defect(self):
        directory = ROOT / "results/astra"
        report = (ROOT / "docs/astra/EVIDENCE.md").read_text()
        meta = json.loads((directory / "dangling-baseline.json").read_bytes())
        rows = [row for page in meta["absent_pages"]
                for row in json.loads((directory / page).read_bytes())["rows"] if row["scope"] == "host"]
        self.assertEqual(len(rows), 107)
        self.assertEqual(len({(r["file"], r["kind"], r["ordinal"]) for r in rows}), len(rows))
        for r in rows:
            rendered = list(table([], [defect(r)]))[2]
            self.assertIn(rendered, report)
        self.assertEqual(report.count(".xml` |"), len(rows))

    def test_five_three_line_bilingual_windows(self):
        report = (ROOT / "docs/astra/EVIDENCE.md").read_text()
        windows = report.split("| Te reo Māori | English |")[1:]
        self.assertEqual(len(windows), 5)
        for window in windows:
            rows = window.strip().split("\n\n")[0].splitlines()[1:]
            self.assertEqual(len(rows), 3)
            for row in rows:
                self.assertEqual(row.count("| #"), 2)
