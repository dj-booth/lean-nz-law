"""Evidence labels on report rows (backlog B3, docs/EVIDENCE-LABELS.md).

Every row of the report carries ``evidence``: ``proved`` rows name the
theorem of their instrument's generated check module, and that theorem's
list holds exactly the proved rows that name it; everything else is
``mechanical``. Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from nzlaw import evidence  # noqa: E402
from nzlaw import generate as G  # noqa: E402
from nzlaw.evidence import LABELS, MECHANICAL, PROVED, THEOREM_KEYS, problems, row_lists  # noqa: E402
from nzlaw.faults import defect_lists  # noqa: E402
from nzlaw.generate import load_instruments  # noqa: E402
from nzlaw.parse_xml import parse_instrument  # noqa: E402
from nzlaw.report import build_report, render_markdown  # noqa: E402

NORMALIZED = ROOT / "fixtures" / "synthetic" / "normalized"
COMMITTED = ROOT / "results" / "fixtures" / "report.json"
CHECKS = ROOT / "Gen" / "Check"

# One instrument whose references take every branch that labels a row: an
# intref to a repealed provision and to an absent id; an extref with an
# empty href, one into a repealed provision of a loaded Act, one to an id
# nowhere, one to its own instrument; an Act citation of a repealed Act;
# and a term link to a repealed definition.
HOST = """<?xml version="1.0"?>
<act id="DLM700" stage="in-force" act.no="1" year="2020"><cover><title>Host Act 2020</title></cover><body>
  <prov id="DLM701"><label>1</label><prov.body><para><text>
    See <intref href="DLM702">section 2</intref>, <intref href="DLM799">section 9</intref>,
    <extref href="">a gap</extref>, <extref href="DLM802">section 2 of the Other Act</extref>,
    <extref href="DLM990">section 4 of the Lost Act</extref>, <extref href="DLM703">section 3</extref>,
    the <leg-title href="DLM900">Old Act 1990</leg-title>, and a <term href="DLM706">gadget</term>.
  </text></para></prov.body></prov>
  <prov id="DLM702" deletion-status="repealed"><label>2</label><prov.body><para><text>Repealed.</text></para></prov.body></prov>
  <prov id="DLM703"><label>3</label><prov.body><para><text>In this Act,—</text>
    <def-para id="DLM705" deletion-status="repealed"><para><text><def-term id="DLM706">gadget</def-term>
      means [Repealed]</text></para></def-para>
  </para></prov.body></prov>
</body></act>
"""
OTHER = """<?xml version="1.0"?>
<act id="DLM800" stage="in-force" act.no="2" year="2001"><cover><title>Other Act 2001</title></cover><body>
  <prov id="DLM801"><label>1</label><prov.body><para><text>Text.</text></para></prov.body></prov>
  <prov id="DLM802" deletion-status="repealed"><label>2</label><prov.body><para><text>Gone.</text></para></prov.body></prov>
</body></act>
"""
OLD = """<?xml version="1.0"?>
<act id="DLM900" stage="in-force" date.terminated="2005-01-01"><cover><title>Old Act 1990</title></cover><body>
  <prov id="DLM901"><label>1</label><prov.body><para><text>Gone.</text></para></prov.body></prov>
</body></act>
"""

THEOREM = re.compile(r"theorem (\w+) :\n    [^\n]*? = (\[[^\n]*\]) := by")
PAIR = re.compile(r'\("((?:[^"\\]|\\.)*)", "((?:[^"\\]|\\.)*)"\)')
LABEL_SUFFIX = re.compile(r" — (?:mechanical|reading-based|proved \(`\w+`\))$")


def lean_lists() -> dict[str, Counter]:
    """Every fault-list theorem of the committed check modules: its
    ``(site, target)`` pairs."""

    found = {}
    for path in sorted(CHECKS.rglob("*.lean")):
        for name, listed in THEOREM.findall(path.read_text(encoding="utf-8")):
            if any(name.endswith("_" + key) for key in THEOREM_KEYS):
                found[name] = Counter(PAIR.findall(listed))
    return found


class LabelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_report(load_instruments(NORMALIZED))

    def test_every_row_has_a_label(self):
        self.assertEqual(problems(self.report), [])
        self.assertEqual(problems(json.loads(COMMITTED.read_text(encoding="utf-8"))), [])
        rows = [row for _, found in row_lists(self.report) for row in found]
        self.assertTrue(rows)
        self.assertTrue(all(row["evidence"] in LABELS for row in rows))

    def test_problems_finds_unlabelled_rows_and_unknown_lists(self):
        self.assertEqual(problems({"dangling_refs": [{"instrument_id": "A"}]}),
                         ["dangling_refs[0]: evidence None"])
        self.assertEqual(problems({"dangling_refs": [{"instrument_id": "A", "evidence": PROVED}]}),
                         ["dangling_refs[0]: proved without lean_theorem and lean_target"])
        self.assertEqual(problems({"dangling_refs": [{"instrument_id": "A", "evidence": "likely"}]}),
                         ["dangling_refs[0]: evidence 'likely'"])
        self.assertEqual(problems({"new_findings": [{"instrument_id": "A"}]}),
                         ["new_findings: a list of objects that is not a known row list"])
        self.assertEqual(problems({"te_reo_parity": {"findings": [{"work_id": "w"}]}}),
                         ["te_reo_parity/findings[0]: evidence None"])
        # Parts of a row are labelled by the row.
        self.assertEqual(problems({"shared_ids": [{"evidence": MECHANICAL, "copies": [{"instrument": "A"}]}]}), [])
        self.assertEqual(problems({"shared_ids": [{"evidence": MECHANICAL, "holders": [{"instrument": "A"}]}]}),
                         ["holders: a list of objects that is not a known row list"])

    def test_summary_counts_rows_by_label(self):
        found = self.report["summary"]["evidence"]
        self.assertEqual(found["dangling_refs"], {PROVED: 3})
        self.assertEqual(found["repealed_provision_refs"], {PROVED: 2})
        self.assertEqual(found["repealed_instrument_refs"], {PROVED: 1})
        self.assertEqual(found["external_unverified_refs"], {MECHANICAL: 1})
        self.assertEqual(found["type_mismatch_refs"], {})
        text = render_markdown(self.report)
        self.assertIn("| Out of (all host sites / live sites only) | Evidence |", text)
        self.assertIn("| Dangling references | 3 | 3 | 12 / 12 host cross-references checked (intref, extref, leg-title) "
                      "| proved 3 |", text)
        self.assertIn("| Reference element type mismatches | 0 | 0 | 3 / 3 host external references and Act citations "
                      "that resolve in a loaded instrument | mechanical |", text)

    def test_markdown_labels_every_row_it_lists(self):
        text = render_markdown(self.report)
        labelled = [line for line in text.splitlines() if LABEL_SUFFIX.search(line)]
        # The report lists every row but the shared ids, which it counts.
        listed = sum(len(rows) for path, rows in row_lists(self.report) if path != "shared_ids")
        self.assertEqual(len(labelled), listed)
        self.assertIn("- `DLM-SYN-HOST` `body:6/1/a/ii` → `DLM-NOPE` (internal, absent) — proved "
                      "(`dlmSynHost_int_dangling`)", text)

    def test_names_come_from_one_place(self):
        self.assertIs(G.module_name, evidence.module_name)
        self.assertEqual(evidence.lean_theorem("DLM-SYN-HOST", "int_dangling"), "dlmSynHost_int_dangling")
        with self.assertRaises(ValueError):
            evidence.lean_theorem("DLM-SYN-HOST", "duplicate_labels")


class LeanTests(unittest.TestCase):
    """The proved rows of the fixtures' report are exactly the entries of
    the fault-list theorems in the committed check modules, which
    ``lake build`` checks."""

    def test_proved_rows_are_the_theorems_lists(self):
        report = build_report(load_instruments(NORMALIZED))
        theorems = lean_lists()
        self.assertEqual(len(theorems), 3 * len(THEOREM_KEYS))
        rows = Counter()
        for _, found in row_lists(report):
            for row in found:
                if row["evidence"] == PROVED:
                    self.assertIn(row["lean_theorem"], theorems)
                    rows[row["lean_theorem"], row["site"], row["lean_target"]] += 1
        for name, pairs in theorems.items():
            mine = Counter({(site, target): number for (theorem, site, target), number in rows.items()
                            if theorem == name})
            self.assertEqual(mine, pairs, name)
        self.assertEqual(sum(rows.values()), 6)


class BranchTests(unittest.TestCase):
    """Each kind of row gets the label its claim has."""

    @classmethod
    def setUpClass(cls):
        parsed = [parse_instrument(text, name, classification="pco")
                  for text, name in ((HOST, "host.xml"), (OTHER, "other.xml"), (OLD, "old.xml"))]
        cls.lists = defect_lists(parsed)

    def labels(self, name: str) -> list[tuple]:
        return sorted((row["site"], row["target_id"], row["evidence"], row.get("lean_theorem"), row.get("lean_target"))
                      for row in self.lists[name] if row["instrument_id"] == "DLM700")

    def test_resolved_references(self):
        self.assertEqual(self.labels("dangling_refs"), [
            ("body:1", "", MECHANICAL, None, None),
            ("body:1", "DLM799", PROVED, "dlm700_int_dangling", "DLM799"),
        ])
        self.assertEqual(self.labels("repealed_provision_refs"), [
            ("body:1", "DLM702", PROVED, "dlm700_int_repealed", "DLM702"),
            ("body:1", "DLM802", PROVED, "dlm700_ext_repealed", "DLM800#DLM802"),
        ])
        self.assertEqual(self.labels("repealed_instrument_refs"), [
            ("body:1", "DLM900", PROVED, "dlm700_ext_repealed_instr", "DLM900"),
        ])

    def test_report_only_lists(self):
        self.assertEqual(self.labels("type_mismatch_refs"), [("body:1", "DLM703", MECHANICAL, None, None)])
        self.assertEqual(self.labels("external_unverified_refs"), [("body:1", "DLM990", MECHANICAL, None, None)])
        self.assertEqual(self.labels("defined_term_faults"), [("body:1", "DLM706", MECHANICAL, None, None)])
        for name in ("duplicate_labels", "duplicate_ids", "shared_ids", "amendment_faults",
                     "amendment_chain_findings", "subdivision_refs", "subdivision_readings"):
            self.assertEqual({row["evidence"] for row in self.lists[name]} - {MECHANICAL}, set(), name)


class CsvTests(unittest.TestCase):
    def test_every_csv_has_an_evidence_column(self):
        # The report writes no CSV today; any CSV added under results/
        # must carry the label on every row.
        for path in sorted((ROOT / "results").rglob("*.csv")):
            with path.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertTrue(rows and "evidence" in rows[0], path)
            self.assertTrue(all(row["evidence"] in LABELS for row in rows), path)


if __name__ == "__main__":
    unittest.main()
