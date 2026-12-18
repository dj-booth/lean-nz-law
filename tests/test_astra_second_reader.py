"""Raw XML controls for the structural second reading."""
from collections import Counter
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from verify import second_reader as reader


class SecondReaderTests(unittest.TestCase):
    def document(self, body):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "act.xml"
        path.write_text('<act id="A"><body>' + body + '</body></act>')
        return reader.Document(path)

    def test_scope_and_ancestor_status(self):
        doc = self.document('<part deletion-status="revoked"><prov id="P"><label>8</label>'
                            '<subprov id="S"><label>1</label></subprov></prov></part>'
                            '<signature-block><prov id="Q"/><amend><prov id="R"/></amend></signature-block>')
        facts = reader.target(doc, doc.ids["S"])
        self.assertEqual((facts["path"], facts["status"], facts["scope"]), ("8/1", "repealed", "host"))
        self.assertEqual(doc.facts(doc.ids["Q"])["scope"], "non-operative")
        self.assertFalse(reader.target(doc, doc.ids["R"])["addressable"])

    def test_ordinal_and_direction(self):
        doc = self.document('<intref href="X">1</intref><intref href="Y">1</intref><prov id="Y"/>')
        row = dict(ref_index=1, target_id="Y", site_status="live", scope="internal", text="1", site="body")
        label, facts = reader.reference(doc, row, row, "dangling", lambda _: [], {})
        self.assertEqual((label, facts["cause"]), (reader.TRUE, "missing"))
        with self.assertRaisesRegex(ValueError, "identity"):
            changed = dict(row, ref_index=0)
            reader.reference(doc, changed, changed, "dangling", lambda _: [], {})
        with self.assertRaisesRegex(ValueError, "resolves"):
            reader.reference(doc, row, row, "dangling", lambda _: [(doc, doc.ids["Y"])], {})

    def test_end_date_matters(self):
        hit = dict(history=[dict(text="Section 7: repealed, on 1 January 2026")])
        for year, expected in [(2024, reader.DESIGN), (2026, reader.TRUE)]:
            wording = f"Initiate a review not later than 30 June {year} under section 7."
            self.assertEqual(reader.inactive(wording, hit)[0], expected)
        self.assertEqual(reader.inactive("Review section 7", hit)[0], reader.TRUE)

    def test_absence_of_deletion_note_checked_beyond_holder(self):
        doc = self.document('<prov id="P" deletion-status="repealed"><label>3</label></prov>'
                            '<history-note><amended-provision>2 to 4</amended-provision></history-note>')
        row = dict(holder_id="P", holder_path="body:3", check="deleted-unrecorded", holder_status="repealed")
        with self.assertRaisesRegex(ValueError, "elsewhere"):
            reader.chain(doc, row, None)

    def test_duplicate_ids_optional_but_status_required(self):
        doc = self.document('<prov><label>1</label></prov>' * 2)
        where = dict(path="1", ids=["", ""])
        row = dict(scope="1", statuses=["live", "live"], kind="live")
        self.assertEqual(reader.duplicate(doc, where, row)[0], reader.TRUE)
        with self.assertRaisesRegex(ValueError, "members"):
            reader.duplicate(doc, where, dict(row, statuses=["expired", "live"]))

    def test_all_100_rows_accounted_for(self):
        report = reader.read(ROOT / "results/astra/second-reader-sample.json")
        rows = report["rows"]
        self.assertEqual(len({r["key"] for r in rows}), 100)
        self.assertEqual(Counter(r["sample"] for r in rows), {1: 50, 2: 50})
        self.assertEqual(len(set(r["type"] for r in rows)), 11)
        self.assertEqual(sum(r["astra"] == r["claude"] for r in rows), 99)
        self.assertEqual(report["disagreements"], [rows[8]["key"]])
        self.assertEqual(report["reason_corrections"], [rows[84]["key"]])
        self.assertIn('href="LMS649420"', rows[8]["evidence"]["xml"][0])
        self.assertEqual(rows[84]["evidence"]["en"]["5"]["xml_lang"], "mi-NZ")
        self.assertEqual([r["number"] for r in rows if r["astra"] == reader.FALSE], [25, 29, 31])
