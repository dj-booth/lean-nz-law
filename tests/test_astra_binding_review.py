"""Coverage and counterexamples for the 6094348 binding comparison."""
from collections import Counter
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify.binding_review import RESULTS, parse_day, read


class BindingReviewTests(unittest.TestCase):
    def setUp(self):
        self.data = read(RESULTS / "brief10/binding.json")
        self.rows = {r["note"]: r for r in self.data["rows"]}

    def test_both_directions_and_assent_delta(self):
        self.assertEqual(len(self.rows), 103)
        claude = {n for n, r in self.rows.items() if r["claude"]}
        self.assertEqual(Counter(self.rows[n]["claude"] for n in claude),
                         {"link": 29, "amending-leg": 22, "nothing": 1})
        defects = [r for page in read(RESULTS / "amend.json")["defect_pages"] for r in read(RESULTS / page)["rows"]
                   if r["reason"] == "work conflict" and not r["holders"]]
        astra = {r["note"] for r in defects if r["class"] == "mismatch"}
        self.assertEqual((len(defects), len(astra)), (59, 54))
        self.assertEqual(claude & astra, {n for n, r in self.rows.items() if r["reason"] == "shared no-holder mismatch"})
        self.assertEqual(len(claude & astra), 8)
        self.assertEqual(self.data["assent_removed"], {"with holder": 7, "format variant": 5})
        self.assertEqual(Counter(r["reason"] for r in self.rows.values()), self.data["totals"])
        prose = (ROOT / "docs/astra/BINDING-6094348.md").read_text()
        for note in claude:
            self.assertIn(note, prose)

    def test_trailing_x_is_never_silently_repaired(self):
        for n in ("DLM195799", "DLM196187", "DLM196705"):
            r = self.rows[n]
            self.assertTrue(r["title"].endswith("x"))
            self.assertEqual((r["title_hits"], r["bound"], r["decision"]),
                             ([], r["numbered"][0], "matched by number"))
            self.assertEqual(r["title"][:-1] == r["identifier_title"], n != "DLM196705")
        self.assertFalse(self.rows["DLM4193703"]["bound"])

    def test_all_applying_dates_already_have_days(self):
        forms = self.data["dates"]
        for row in forms:
            date, mode = parse_day(row["text"])
            self.assertEqual((str(date), mode), (row["day"], "qualified"))
        for phrase, count in (("in relation to", 5), ("with respect to", 17), ("for", 1)):
            self.assertEqual(sum(r["count"] for r in forms if "(applying " + phrase in r["text"]), count)
