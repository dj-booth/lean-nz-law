"""Backlog B7: the seeded, stratified findings sample (docs/review/findings_sample.py).

A small synthetic report: the draw takes each type's quota, one row per
instrument first; it never takes a row of an earlier sample, and takes rows
of an earlier sample's instruments only when a type would fall short. The
score counts true and deliberate findings as correct, with Wilson 95%
intervals.

Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs" / "review"))

import findings_sample as F  # noqa: E402

NO_NORM = ROOT / "no-such-folder"


def ref(instrument: str, index: int, text: str = "section 1") -> dict:
    return {"instrument_id": instrument, "instrument_title": f"{instrument} Act 2001", "ref_index": index,
            "site": "body:1", "target_id": f"DLM{index}", "reason": "absent", "text": text}


def report() -> dict:
    empty = {name: [] for name in F.TYPES.values() if "." not in name}
    return {**empty, "te_reo_parity": {"findings": []},
            "dangling_refs": [ref("A", 1), ref("A", 2), ref("B", 3), ref("C", 4)],
            "defined_term_faults": [ref("D", 5), ref("D", 6), ref("D", 7)]}


def quota(**counts: int) -> dict[str, int]:
    return {kind: counts.get(kind.replace("-", "_"), 0) for kind in F.TYPES}


class DrawTests(unittest.TestCase):
    def test_one_row_per_instrument_first_then_the_types_other_rows(self):
        rows = F.draw(report(), quota(dangling=3), 7, set(), NO_NORM)["rows"]
        self.assertEqual(sorted(row["instrument_id"] for row in rows), ["A", "B", "C"])
        self.assertTrue(all(row["fresh_instrument"] for row in rows))
        rows = F.draw(report(), quota(dangling=4), 7, set(), NO_NORM)["rows"]
        self.assertEqual(sorted(row["instrument_id"] for row in rows), ["A", "A", "B", "C"])
        self.assertEqual([row["fresh_instrument"] for row in rows], [True, True, True, False])
        # The same seed draws the same rows in the same order.
        again = F.draw(report(), quota(dangling=4), 7, set(), NO_NORM)["rows"]
        self.assertEqual([row["key"] for row in rows], [row["key"] for row in again])

    def test_an_earlier_samples_rows_are_never_taken_and_its_instruments_only_to_fill_a_quota(self):
        earlier = F.key("defined-term", ref("D", 5))
        out = F.draw(report(), quota(dangling=3, defined_term=2), 7, {"A", "D"}, NO_NORM, frozenset({earlier}))
        rows = out["rows"]
        # Dangling: B and C are fresh; A, an earlier sample's instrument, is
        # left out until the quota falls short, then the third pass takes
        # one of its rows.
        dangling = [row for row in rows if row["type"] == "dangling"]
        self.assertEqual(sorted(row["instrument_id"] for row in dangling), ["A", "B", "C"])
        self.assertEqual(sorted((row["instrument_id"], row["earlier_sample_instrument"]) for row in dangling),
                         [("A", True), ("B", False), ("C", False)])
        # Defined-term: every row is D's; D's sampled row 5 is never taken.
        terms = [row for row in rows if row["type"] == "defined-term"]
        self.assertEqual(sorted(row["row"]["ref_index"] for row in terms), [6, 7])
        self.assertTrue(all(row["earlier_sample_instrument"] and not row["fresh_instrument"] for row in terms))
        self.assertEqual((out["excluded_instruments"], out["excluded_rows"]), (2, 1))
        # A quota larger than the rows left takes what there is.
        rows = F.draw(report(), quota(defined_term=5), 7, {"D"}, NO_NORM, frozenset({earlier}))["rows"]
        self.assertEqual(len(rows), 2)


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.sample = F.draw(report(), quota(dangling=4), 7, set(), NO_NORM)
        keys = [row["key"] for row in self.sample["rows"]]
        self.verdicts = {keys[0]: {"verdict": "true", "reason": "a | b"},
                         keys[1]: {"verdict": "deliberate", "reason": "on purpose"},
                         keys[2]: {"verdict": "true", "reason": "broken"},
                         keys[3]: {"verdict": "false-positive", "reason": "not so"}}

    def test_precision_counts_true_and_deliberate_with_a_wilson_interval(self):
        scored = F.score(self.sample, self.verdicts)
        dangling = scored["types"]["dangling"]
        self.assertEqual((dangling["sampled"], dangling["true"], dangling["deliberate"], dangling["false_positive"]),
                         (4, 2, 1, 1))
        self.assertEqual((dangling["precision"], dangling["wilson95"], dangling["true_share"], dangling["below_90"]),
                         (0.75, [0.301, 0.954], 0.5, True))
        self.assertEqual(scored["overall"]["precision"], 0.75)
        self.assertEqual(F.wilson(50, 50), [0.929, 1.0])
        self.assertIsNone(F.wilson(0, 0))

    def test_every_row_needs_a_known_verdict(self):
        first = self.sample["rows"][0]["key"]
        with self.assertRaises(SystemExit):
            F.score(self.sample, {key: value for key, value in self.verdicts.items() if key != first})
        with self.assertRaises(SystemExit):
            F.score(self.sample, {**self.verdicts, first: {"verdict": "maybe", "reason": ""}})

    def test_the_table_has_one_row_per_finding(self):
        lines = F.table(self.sample, self.verdicts).splitlines()
        self.assertEqual(len(lines), 2 + 4)
        self.assertTrue(lines[0].startswith("| # | Type | Instrument | Site | Target | XML location | Verdict |"))
        self.assertIn("a \\| b", lines[2])
        self.assertIn("DLM", lines[2])


class CommittedSampleTests(unittest.TestCase):
    """The committed draws, verdicts and scores, and docs/FINDINGS-SAMPLE.md,
    say the same. Queue 13 corrected sample 2 row 35's reason after Astra's
    second reading, in the verdicts, the scored file and the doc's table
    together; this keeps the three from drifting apart."""

    def test_each_table_and_score_is_what_the_committed_verdicts_give(self):
        folder = ROOT / "results" / "review"
        doc = (ROOT / "docs" / "FINDINGS-SAMPLE.md").read_text(encoding="utf-8")
        numbered = re.compile(r"^\| \d+ \| ")
        rows = [line for line in doc.splitlines() if numbered.match(line)]
        # Astra's reader (tools/verify/second_reader.py) expects exactly the
        # two tables of 50 rows: no other table row may start with a number.
        self.assertEqual(len(rows), 100)
        for number in (1, 2):
            prefix = f"findings-sample-{number}"
            sample = json.loads((folder / f"{prefix}.json").read_text(encoding="utf-8"))
            verdicts = json.loads((folder / f"{prefix}-verdicts.json").read_text(encoding="utf-8"))
            scored = json.loads((folder / f"{prefix}-scored.json").read_text(encoding="utf-8"))
            made = [line for line in F.table(sample, verdicts).splitlines() if numbered.match(line)]
            self.assertEqual(made, rows[(number - 1) * 50:number * 50], prefix)
            self.assertEqual(F.score(sample, verdicts), scored, prefix)

    def test_the_corrected_reason_and_both_readers_verdicts(self):
        verdicts = json.loads((ROOT / "results/review/findings-sample-2-verdicts.json").read_text(encoding="utf-8"))
        row35 = verdicts["parity#LMS379245#2#label sequence#language headings#LMS379259#None"]
        self.assertEqual(row35["verdict"], "true")
        self.assertIn("first differ in (7)", row35["reason"])
        self.assertNotIn("with no (5)", row35["reason"])
        # Sample 1 row 9 keeps the first reader's verdict; the second
        # reader's "deliberate" is recorded in the doc, section 12.
        sample1 = json.loads((ROOT / "results/review/findings-sample-1.json").read_text(encoding="utf-8"))
        first = json.loads((ROOT / "results/review/findings-sample-1-verdicts.json").read_text(encoding="utf-8"))
        self.assertEqual(first[sample1["rows"][8]["key"]]["verdict"], "true")


if __name__ == "__main__":
    unittest.main()
