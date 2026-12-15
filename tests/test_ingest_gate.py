"""Fail-closed ingest of a whole corpus (AUDIT-3 item 7)."""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import ingest as ingest_cli  # noqa: E402
from nzlaw.corpus import CorpusIds  # noqa: E402
from nzlaw.faults import IN_ANOTHER_CORPUS_INSTRUMENT, IN_ANOTHER_UNPARSED_COPY, defect_lists  # noqa: E402
from nzlaw.parse_xml import KNOWN_ELEMENTS, UnknownMarkup, parse_instrument, unvetted_ids  # noqa: E402
from xml.etree import ElementTree as ET  # noqa: E402

GOOD = """<?xml version="1.0"?>
<act id="DLM1" stage="in-force"><cover><title>Good Act 2001</title></cover><body>
  <prov id="DLM2"><label>1</label><prov.body><para><text>Text.</text></para></prov.body></prov>
</body></act>
"""
# Markup outside the vocabulary: an invented block and attribute. Every name
# in the corpus has been decided since AUDIT-5 item 2, so a regulation, its
# explanatory note and an Arbortext link are all read now.
UNSEEN = """<?xml version="1.0"?>
<regulation id="LMS10" xmlns:atidlm="http://www.arbortext.com/namespace/atidlm">
  <cover><title>Unseen Regulations 2020</title></cover><body>
  <prov id="LMS11"><label>1</label><prov.body><para><text>See
    <atidlm:link atidlm:xmlId="LMS13"><atidlm:linkcontent>section 1</atidlm:linkcontent>
      <atidlm:resourcepair atidlm:markupType="extref" atidlm:targetXmlId="DLM2" atidlm:sourceXmlId="LMS13"/>
    </atidlm:link>.
  </text></para></prov.body></prov>
  <mystery-note id="LMS12" mystery.flag="yes"><para><text>Not checked.</text></para></mystery-note>
</body></regulation>
"""
# Unseen markup and, elsewhere in the same file, a link on an element the
# parser does not read (SR 2016/225 has a quote.in with an href): both are
# listed.
TWO_REASONS = UNSEEN.replace('id="LMS10"', 'id="LMS30"').replace(
    "</body>",'<prov id="LMS31"><label>2</label><prov.body><para><text><quote.in href="DLM6955623">x</quote.in>'
    '</text></para></prov.body></prov></body>')
BAD_VALUE = GOOD.replace('<prov id="DLM2">', '<prov id="DLM2" deletion-status="vanished">').replace("DLM1", "DLM5")
BROKEN = "<act id='DLM9'><body>"
TWIN = GOOD.replace("Good Act 2001", "Good Act 2001 (copy)")
# A loaded Act whose intrefs point at ids only the refused files carry.
CITER = """<?xml version="1.0"?>
<act id="DLM20" stage="in-force"><cover><title>Citer Act 2002</title></cover><body>
  <prov id="DLM21"><label>1</label><prov.body><para><text>See <intref href="LMS11">regulation 1</intref>,
    <intref href="LMS12">the note</intref> and <intref href="DLM2">section 1</intref>.</text></para></prov.body></prov>
</body></act>
"""


class GateTests(unittest.TestCase):
    def test_unknown_markup_is_refused_with_every_name(self):
        with self.assertRaises(UnknownMarkup) as caught:
            parse_instrument(UNSEEN, "u.xml", "pco")
        error = caught.exception
        self.assertEqual(error.reason, "unseen-markup")
        self.assertEqual(error.elements, ["mystery-note"])
        self.assertEqual(error.attributes, ["mystery.flag"])
        self.assertEqual(error.ident, "LMS12")
        self.assertEqual([problem.reason for problem in error.reasons], ["unseen-markup"])

    def test_every_reason_is_listed_not_only_the_first(self):
        with self.assertRaises(UnknownMarkup) as caught:
            parse_instrument(TWO_REASONS, "t.xml", "pco")
        record = caught.exception.record()
        self.assertEqual(record["reason"], "unseen-markup")
        self.assertEqual([(row["reason"], row["elements"], row["attributes"], row["id"]) for row in record["reasons"]],
                         [("unseen-markup", ["mystery-note"], ["mystery.flag"], "LMS12"),
                          ("unread-href", ["quote.in"], ["href"], None)])

    def test_the_parser_tables_extend_the_pilot_vocabulary(self):
        self.assertTrue({"head6", "footnote", "deletewords", "explnote", "regulation"} <= KNOWN_ELEMENTS)
        self.assertIn("{http://www.arbortext.com/namespace/atidlm}link", KNOWN_ELEMENTS)
        self.assertNotIn("mystery-note", KNOWN_ELEMENTS)

    def test_only_ids_in_or_under_unseen_markup_are_unvetted(self):
        # The prov outside the unseen block is read by the checked rules.
        self.assertEqual(unvetted_ids(ET.fromstring(UNSEEN)), {"LMS12"})

    def test_corpus_index_classifies_refused_files_outside_unseen_markup(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "secondary-legislation_pco-drafted_2020_1_en_x.xml").write_text(UNSEEN, encoding="utf-8")
            (root / "act_public_2001_5_en_x.xml").write_text(BAD_VALUE, encoding="utf-8")
            corpus = CorpusIds.build(sorted(root.glob("*.xml")), root=root)
        classes = {ident: [(h["kind"], h["class"]) for h in corpus.holders(ident)]
                   for ident in ("LMS10", "LMS11", "LMS12", "DLM2")}
        self.assertEqual(classes, {"LMS10": [("regulation", "host")], "LMS11": [("prov", "host")],
                                   "LMS12": [("mystery-note", "unparsed")], "DLM2": [("prov", "unparsed")]})
        stats = corpus.stats()
        self.assertEqual((stats["parsed"], stats["refused"], stats["refused_but_classified"]), (0, 2, 1))
        self.assertEqual(stats["unparsed_copies"], 1 + 2)
        # Dangling either way; the reason says when the other copy's class is unknown.
        lists = defect_lists([parse_instrument(CITER, "act_public_2002_2_en_x.xml", "pco")], corpus)
        reasons = {row["target_id"]: row["reason"] for row in lists["dangling_refs"]}
        self.assertEqual(reasons, {"LMS11": IN_ANOTHER_CORPUS_INSTRUMENT, "LMS12": IN_ANOTHER_UNPARSED_COPY,
                                   "DLM2": IN_ANOTHER_UNPARSED_COPY})

    def test_cli_reads_every_file_lists_refusals_and_exits_2(self):
        with TemporaryDirectory() as tmp:
            src = Path(tmp) / "xml"
            (src / "sub").mkdir(parents=True)
            files = {"a.xml": GOOD, "b.xml": UNSEEN, "c.xml": BAD_VALUE, "d.xml": BROKEN, "sub/e.xml": TWIN}
            for name, text in files.items():
                (src / name).write_text(text, encoding="utf-8")
            out = Path(tmp) / "norm"
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                code = ingest_cli.main([str(src), "--recursive", "-o", str(out), "--classification", "pco"])
            self.assertEqual(code, 2)
            self.assertEqual(sorted(path.name for path in out.glob("*.json")), ["DLM1.json"])
            report = json.loads((Path(tmp) / "norm.refusals.json").read_text(encoding="utf-8"))
            summary = report["summary"]
            self.assertEqual((summary["files_read"], summary["normalized"], summary["refused"]), (5, 1, 4))
            self.assertEqual(summary["refused_by_reason"],
                             {"collision": 1, "not-well-formed": 1, "unseen-markup": 1, "unseen-value": 1})
            by_file = {row["file"]: row for row in report["refusals"]}
            self.assertEqual(by_file["b.xml"]["elements"], ["mystery-note"])
            self.assertEqual([row["reason"] for row in by_file["b.xml"]["reasons"]], ["unseen-markup"])
            self.assertEqual(by_file["c.xml"]["attributes"], ["deletion-status=vanished"])
            self.assertEqual(by_file["e.xml"]["reason"], "collision")
            self.assertEqual(summary["refused_files_by_element"]["mystery-note"], 1)
            self.assertIn('"refused": 4', err.getvalue())


if __name__ == "__main__":
    unittest.main()
