"""Corpus link and chronology controls."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.amend import (annual_key, chain_bindings, link_evidence, note_dates,
                         amended_address, monotonicity, provision_check)
from verify.amendments import conflict_class, join_votes, targets
from verify.links import Target
from verify.pilot_review import history_vote, LEGACY_IDENTIFIER


class ChainTests(unittest.TestCase):
    def test_local_and_instrument_numbers(self):
        for suffix, key in [("(1999 No 2 (L))", ("L", "1999", "2")),
                            ("(1999 No 2 (P))", ("P", "1999", "2")),
                            ("(LI 2021/007)", ("secondary", "2021", "7"))]:
            name = ET.fromstring(f"<note><name>X</name> {suffix}</note>")[0]
            self.assertEqual(annual_key(name), key)

    def test_sl_vote_and_archived_comparison(self):
        note = ET.Element("history-note")
        for prefix in ("SR", "LI", "SL"):
            note.text = f"({prefix} 2024/007)"
            self.assertEqual(history_vote(note), prefix + " 2024/7")
        self.assertIsNone(history_vote(note, LEGACY_IDENTIFIER))
        note.text += " (LI 2024/7)"
        self.assertIsNone(history_vote(note))

    def test_competing_signals(self):
        index = SimpleNamespace(titles={"example": {"A"}}, ids={"id": [Target("B", "prov", "", False)]})
        name = ET.fromstring("<name>Example</name>")
        ref = ET.Element("ref", href="id")
        self.assertEqual(link_evidence(index, {}, name, ref), ("conflict", None))
        self.assertEqual(link_evidence(index, {}, None, ref), ("matched by href", "B"))
        self.assertEqual(link_evidence(index, {}, name, None), ("title-only", "A"))

    def test_conflict_fixtures_and_totals(self):
        from collections import Counter
        folder = ROOT / "results/astra"
        report = json.loads((folder / "amend.json").read_bytes())
        rows = [r for p in report["defect_pages"] for r in json.loads((folder / p).read_bytes())["rows"]
                if r["reason"] == "work conflict"]
        self.assertEqual(len(rows), 123)
        for part, selected in [("all", rows), ("with_holder", [r for r in rows if r["holders"]]),
                               ("without_holder", [r for r in rows if not r["holders"]])]:
            self.assertEqual(Counter(r["class"] for r in selected), report["work_conflicts"][part])
        for sample in json.loads((ROOT / "fixtures/astra/work-conflicts.json").read_bytes()):
            expected = sample.pop("expected")
            row, = [r for r in rows if r["note"] == sample["note"]]
            self.assertEqual(sample, {k: row[k] for k in sample})
            self.assertEqual(row["class"], expected)
            keys = {}
            if row["annual"]:
                _, year, number = row["annual"]
                keys = {("secondary", year, number): {f"secondary-legislation_pco-drafted_{year}_{number}"},
                        ("act", year, number): {f"act_public_{year}_{number}"}}
            self.assertEqual(conflict_class(row["annual"], set(row["holders"]),
                                            set(row["title_works"]), keys), expected)

    def test_unbalanced_names_and_refs(self):
        self.assertEqual(chain_bindings(["A"], [1, 2]), [("A", 1), ("A", 2)])
        self.assertEqual(chain_bindings(["A", "B"], [1]), [("A", None), ("B", None), (None, 1)])

    def test_subsection_and_nested_paragraph(self):
        root = ET.fromstring("""<body><prov id="t"><label>12</label><prov.body>
            <subprov><label>3</label><para><label-para><label>b</label></label-para></para></subprov>
            </prov.body></prov><quote><prov id="other"><label>12</label></prov></quote></body>""")
        def check(address, href="t"):
            return provision_check(*targets(root), href, address, None)[0]
        self.assertEqual(check("s 12(3)(b)"), "address verified")
        self.assertEqual(check("section 12(3)(a)"), "missing subdivision")
        self.assertEqual(check("section 12(4)"), "missing subdivision")
        self.assertEqual(check("s 13"), "label conflict")
        self.assertEqual(check("s 12", "bad"), "label only")
        self.assertEqual(check("s 13", "bad"), "missing provision")
        self.assertEqual(check("sections 12 and 13"), "href only, address unparsed")

    def test_deleted_later_needs_date(self):
        root = ET.fromstring("""<body><prov id="t" deletion-status="repealed"><label>12</label>
            <notes><history><history-note><amended-provision>Section 12</amended-provision>:
            <amending-operation>repealed</amending-operation><amendment-date>1 May 2011</amendment-date>
            </history-note></history></notes></prov></body>""")
        for day, status in [("2010-01-01", "later deletion recorded"), ("2012-01-01", "deleted, timing undetermined")]:
            self.assertEqual(provision_check(*targets(root), "t", "s 12(3)", day)[0], status)

    def test_monotonicity_by_address(self):
        for days, expected in [([1, 1], ("constant", [])), ([1, 2], ("ascending", [])),
                               ([3, 2, 2, 1], ("descending", [])), ([1, 3, 2], ("mixed", [2]))]:
            self.assertEqual(monotonicity([(d, {}) for d in days]), expected)
        note = ET.fromstring("<note><amended-provision>Section 2</amended-provision> "
                             "<emphasis>term</emphasis>: <amending-operation>added</amending-operation></note>")
        self.assertEqual(amended_address(note), "section 2 term")
        self.assertEqual(note_dates(ET.fromstring("<note>added on 1 April 2022</note>")), ["2022-04-01"])

    def test_reconciliation_by_href_and_identifier(self):
        self.assertEqual([r[0] for r in join_votes({"a": 1, "b": 2, "c": 3}, {"b": 2, "c": 4, "d": 5})],
                         ["Astra only", "confirmed", "different", "Claude only"])

    def test_layout_and_partial_address_are_coverage(self):
        for xml, status in [
            ('<schedule><prov><label>12</label><subprov><label>a</label></subprov></prov></schedule>',
             'schedule label only'),
            ('<external-document/>', 'external document only'),
            ('<prov><label>12</label><subprov><label>1</label><label-para><label>a</label>'
             '</label-para></subprov></prov>', 'indirect label'),
            ('<prov><label>12</label><prov.body>Amendment(s) incorporated in the Act(s).</prov.body></prov>',
             'consolidation summary')]:
            lookup = targets(ET.fromstring('<act>' + xml + '</act>'))
            self.assertEqual(provision_check(*lookup, "root", "s 12(a)", None)[0], status)

    def test_corpus_totals_and_pages(self):
        from collections import Counter
        root = ROOT / "results/astra"
        report = json.loads((root / "amend.json").read_bytes())
        self.assertEqual(report["totals"]["notes"], 186767)
        self.assertEqual(sum(report["names"].values()), 185598)
        self.assertEqual(sum(report["provisions"].values()), 176618)
        self.assertEqual(sum(report["work_coverage"].values()), sum(report["links"].values()))
        self.assertEqual(report["unmatched"]["notes"], 3375)
        self.assertEqual(sum(report["unmatched"]["names"].values()), 3386)
        def rows(files):
            for name in files:
                self.assertLess((root / name).stat().st_size, 1000000)
                yield from json.loads((root / name).read_bytes())["rows"]
        defects = Counter()
        for row in rows(report["defect_pages"]):
            self.assertTrue(row["excerpt"])
            defects[row["reason"]] += 1
        self.assertEqual(defects, report["defects"])
        data = report["reconciliation"]
        self.assertTrue(data["revision"].startswith("3a6ed75"))
        self.assertEqual(data["claude"], 43324)
        self.assertEqual(data["unique_pairs"], {"Astra": 0, "Claude": 0})
        self.assertEqual(data["sl_links"], {"match": 11182, "mismatch": 7, "nowhere": 21})
        self.assertEqual(Counter(r[0] for r in rows(data["pages"])), data["outcomes"])
